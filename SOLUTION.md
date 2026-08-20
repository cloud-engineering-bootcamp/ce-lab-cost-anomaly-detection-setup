
# Cost Anomaly Detection Setup — Solution

## Lab M7.06

This document records the completed solution for **Lab M7.06 — Cost Anomaly Detection Setup**.

The lab configures AWS Cost Anomaly Detection to identify unexpected increases in cloud spending and notify the appropriate recipients through Amazon SNS and email.

### Completed components

* Amazon SNS topic for anomaly alerts
* Confirmed email subscription
* All-services Cost Anomaly Detection monitor
* EC2-specific Cost Anomaly Detection monitor
* Immediate anomaly subscription for all AWS services
* Daily EC2 anomaly digest
* Configurable alert frequency
* Cost Anomaly Detection console verification
* Anomaly alert flow documentation
* Incident-response runbook

---

## 1. Create an SNS Topic for Anomaly Alerts

A dedicated SNS topic was created for Cost Anomaly Detection notifications.

```bash
TOPIC_ARN=$(aws sns create-topic \
  --name cost-anomaly-alerts \
  --query 'TopicArn' \
  --output text)

echo "Topic ARN: $TOPIC_ARN"
```

The resulting topic was used as the notification destination for the immediate anomaly subscription.

### Email subscription

An email subscription was added to the SNS topic:

```bash
aws sns subscribe \
  --topic-arn "$TOPIC_ARN" \
  --protocol email \
  --notification-endpoint your-email@example.com
```

The confirmation link received by email was opened to move the subscription into the `Confirmed` state.

The subscription was then verified:

```bash
aws sns list-subscriptions-by-topic \
  --topic-arn "$TOPIC_ARN"
```

The final configuration showed the email subscription associated with the `cost-anomaly-alerts` topic and confirmed.

### Screenshot

![SNS topic creation](screenshots/01-create-an-sns-topic-for-anomaly-alert-amazon-sns.png)

![SNS email subscription](screenshots/01-create-an-sns-topic-for-anomaly-alert-email.png)

![Confirmed SNS subscription](screenshots/01-create-an-sns-topic-for-anomaly-alert-confirmed.png)

---

## 2. Create the All-Services Anomaly Monitor

Cost Anomaly Detection supports a single dimensional service monitor per account. Therefore, an existing monitor was checked before attempting to create another one.

```bash
ALL_MONITOR_ARN=$(aws ce get-anomaly-monitors \
  --query 'AnomalyMonitors[?MonitorType==`DIMENSIONAL` && MonitorDimension==`SERVICE`].MonitorArn | [0]' \
  --output text)

if [[ "$ALL_MONITOR_ARN" != "None" && -n "$ALL_MONITOR_ARN" ]]; then
  echo "Reusing existing all-services monitor: $ALL_MONITOR_ARN"
else
  ALL_MONITOR_ARN=$(aws ce create-anomaly-monitor \
    --anomaly-monitor '{
      "MonitorName": "all-services-monitor",
      "MonitorType": "DIMENSIONAL",
      "MonitorDimension": "SERVICE"
    }' \
    --query 'MonitorArn' \
    --output text)

  echo "Created new all-services monitor: $ALL_MONITOR_ARN"
fi
```

This approach prevents the command from failing if AWS had already provisioned a default service monitor.

The monitor was verified with:

```bash
aws ce get-anomaly-monitors
```

The required configuration is:

| Property          | Value            |
| ----------------- | ---------------- |
| Monitor type      | `DIMENSIONAL`  |
| Monitor dimension | `SERVICE`      |
| Scope             | All AWS services |

### Screenshot

![All-services anomaly monitor](screenshots/02-create-an-all-services-anomaly-monitor.png)

---

## 3. Create the EC2-Scoped Anomaly Monitor

A custom monitor was created to focus specifically on EC2 spending.

AWS custom anomaly monitors use a **Cost Category** to define the spending subset. Therefore, an EC2 Cost Category was created first.

### 3.1 Create the EC2 Cost Category

```bash
aws ce create-cost-category-definition \
  --name "EC2Tracking" \
  --rule-version "CostCategoryExpression.v1" \
  --rules '[
    {
      "Value": "EC2",
      "Type": "REGULAR",
      "Rule": {
        "Dimensions": {
          "Key": "SERVICE_CODE",
          "Values": ["AmazonEC2"]
        }
      }
    }
  ]'
```

### Existing Cost Category

If the command returns:

```text
Cost category name EC2Tracking already exists
```

the Cost Category has already been created and should **not** be created again.

Instead, its ARN can be retrieved with:

```bash
CATEGORY_ARN=$(aws ce list-cost-category-definitions \
  --query 'CostCategoryReferences[?Name==`EC2Tracking`].CostCategoryArn' \
  --output text)

echo "Cost Category ARN: $CATEGORY_ARN"
```

This was the situation encountered during the lab setup, so the existing `EC2Tracking` Cost Category was reused.

### 3.2 Create the EC2 Monitor

The custom anomaly monitor was configured to use the `EC2Tracking` Cost Category:

```bash
aws ce create-anomaly-monitor \
  --anomaly-monitor '{
    "MonitorName": "ec2-cost-monitor",
    "MonitorType": "CUSTOM",
    "MonitorSpecification": {
      "CostCategories": {
        "Key": "EC2Tracking",
        "Values": ["EC2"]
      }
    }
  }'
```

The monitor ARN was retrieved using:

```bash
EC2_MONITOR_ARN=$(aws ce get-anomaly-monitors \
  --query 'AnomalyMonitors[?MonitorName==`ec2-cost-monitor`].MonitorArn' \
  --output text)

echo "EC2 Monitor ARN: $EC2_MONITOR_ARN"
```

Both monitors were then listed:

```bash
aws ce get-anomaly-monitors \
  --query 'AnomalyMonitors[].{Name:MonitorName, Type:MonitorType, ARN:MonitorArn}' \
  --output table
```

The resulting configuration contains:

| Monitor              | Type            | Scope                         |
| -------------------- | --------------- | ----------------------------- |
| All-services monitor | `DIMENSIONAL` | All AWS services              |
| EC2 cost monitor     | `CUSTOM`      | `EC2Tracking` Cost Category |

### Screenshot

![EC2 service-scoped anomaly monitor](screenshots/03-create-a-service-scoped-monitor-for-ec2.png)

---

## 4. Create Anomaly Subscriptions

Two anomaly subscriptions were configured with different thresholds and frequencies.

### Subscription 1 — Immediate All-Services Alerts

The all-services monitor was connected to the SNS topic.

```bash
aws ce create-anomaly-subscription \
  --anomaly-subscription '{
    "SubscriptionName": "all-services-immediate",
    "MonitorArnList": ["'"$ALL_MONITOR_ARN"'"],
    "Subscribers": [
      {
        "Address": "'"$TOPIC_ARN"'",
        "Type": "SNS"
      }
    ],
    "Frequency": "IMMEDIATE",
    "ThresholdExpression": {
      "Dimensions": {
        "Key": "ANOMALY_TOTAL_IMPACT_ABSOLUTE",
        "Values": ["10"],
        "MatchOptions": ["GREATER_THAN_OR_EQUAL"]
      }
    }
  }'
```

This subscription is configured to send an alert immediately when the estimated anomaly impact reaches **$10 or more**.

### Subscription 2 — Daily EC2 Digest

A second subscription was configured for the EC2 monitor.

```bash
aws ce create-anomaly-subscription \
  --anomaly-subscription '{
    "SubscriptionName": "ec2-daily-digest",
    "MonitorArnList": ["'"$EC2_MONITOR_ARN"'"],
    "Subscribers": [
      {
        "Address": "your-email@example.com",
        "Type": "EMAIL"
      }
    ],
    "Frequency": "DAILY",
    "ThresholdExpression": {
      "Dimensions": {
        "Key": "ANOMALY_TOTAL_IMPACT_ABSOLUTE",
        "Values": ["5"],
        "MatchOptions": ["GREATER_THAN_OR_EQUAL"]
      }
    }
  }'
```

The EC2 subscription therefore reports anomalies with an estimated impact of **$5 or more** in a daily email digest.

The subscriptions were verified using:

```bash
aws ce get-anomaly-subscriptions \
  --query 'AnomalySubscriptions[].{Name:SubscriptionName, Frequency:Frequency}' \
  --output table
```

Expected configuration:

| Subscription               | Frequency     | Threshold | Monitor      |
| -------------------------- | ------------- | --------: | ------------ |
| `all-services-immediate` | `IMMEDIATE` |       $10 | All services |
| `ec2-daily-digest`       | `DAILY`     |        $5 | EC2          |

### Screenshot

![Anomaly subscriptions and thresholds](screenshots/04-create-anomaly-subscriptions-with-thresholds.png)

---

## 5. Configure Alert Frequency

AWS Cost Anomaly Detection provides three alert frequency options:

| Frequency     | Description                                                           | Recommended use         |
| ------------- | --------------------------------------------------------------------- | ----------------------- |
| `IMMEDIATE` | Sends an alert as soon as the anomaly meets the configured conditions | Critical cost spikes    |
| `DAILY`     | Sends a daily summary                                                 | Routine monitoring      |
| `WEEKLY`    | Sends a weekly summary                                                | Low-priority monitoring |

The EC2 subscription was temporarily changed to `WEEKLY` to verify the configuration option:

```bash
SUBSCRIPTION_ARN=$(aws ce get-anomaly-subscriptions \
  --query 'AnomalySubscriptions[?SubscriptionName==`ec2-daily-digest`].SubscriptionArn' \
  --output text)

aws ce update-anomaly-subscription \
  --subscription-arn "$SUBSCRIPTION_ARN" \
  --frequency "WEEKLY"
```

It was then restored to `DAILY`:

```bash
aws ce update-anomaly-subscription \
  --subscription-arn "$SUBSCRIPTION_ARN" \
  --frequency "DAILY"
```

For production, `IMMEDIATE` is appropriate for significant cost anomalies that require rapid investigation, while `DAILY` is useful for routine cost monitoring.

### Screenshot

![Alert preference and frequency configuration](screenshots/05-configure-alert-preference-and-update-frequency-options.png)

---

## 6. Verify the Cost Anomaly Detection Console

The AWS Cost Management console was used to verify the completed configuration.

### Monitors

The **Monitors** page confirms that the all-services and EC2-specific monitors are configured.

![Cost Anomaly Detection monitors](screenshots/06-monitors-list-console.png)

### Subscriptions

The **Subscriptions** page confirms the configured notification subscriptions.

![Cost Anomaly Detection subscriptions](screenshots/06-subscriptions-list-console.png)

### Anomaly History

The **Anomaly history** page was also reviewed.

A newly configured account may have no anomalies yet. An empty history page is therefore a valid result.

![Cost Anomaly Detection anomaly history](screenshots/06-anomaly-history-page-console.png)

---

## 7. Alert Flow

The completed alert flow is:

```text
AWS spending
     |
     v
Cost Anomaly Detection
     |
     v
ML model compares spending against historical baseline
     |
     v
Anomaly detected
     |
     v
Threshold evaluated
     |
     +--------------------------+
     |                          |
     v                          v
All-services monitor       EC2 monitor
     |                          |
     v                          v
$10 threshold              $5 threshold
     |                          |
     v                          v
SNS / Immediate            Email / Daily
     |                          |
     +------------+-------------+
                  |
                  v
             Engineer
                  |
                  v
        Investigate root cause
                  |
                  v
        Take corrective action
                  |
                  v
        Document the incident
```

### Important notification fields

An anomaly notification can provide information such as:

* Anomaly ID
* Monitor name
* Root cause service
* Usage type
* Estimated financial impact
* Start date
* Anomaly score

These details allow the engineer to quickly identify the source and severity of unexpected spending.

---

## 8. Incident Response Runbook

### Severity Levels

| Level | Estimated impact | Response time     | Escalation          |
| ----- | ---------------: | ----------------- | ------------------- |
| P1    |       > $100/day | 30 minutes        | Team Lead + Manager |
| P2    |     $50–100/day | 2 hours           | Team Lead           |
| P3    |      $10–50/day | Next business day | Self-resolve        |

### Step 1 — Acknowledge the Alert

* Confirm receipt of the SNS/email notification.
* Record the anomaly ID.
* Notify the appropriate team channel.
* Determine the initial severity.

### Step 2 — Identify the Root Cause

Review recent anomalies:

```bash
aws ce get-anomalies \
  --date-interval '{"StartDate":"2026-03-01","EndDate":"2026-03-07"}' \
  --query 'Anomalies[].{ID:AnomalyId, Score:AnomalyScore, Impact:Impact.TotalImpact}'
```

Review service-level costs:

```bash
aws ce get-cost-and-usage \
  --time-period Start=2026-03-06,End=2026-03-07 \
  --granularity DAILY \
  --metrics "BlendedCost" \
  --group-by Type=DIMENSION,Key=SERVICE
```

### Step 3 — Investigate Resources

For potential EC2-related anomalies:

```bash
aws ec2 describe-instances \
  --filters "Name=launch-time,Values=2026-03-06*" \
  --query 'Reservations[].Instances[].{ID:InstanceId, Type:InstanceType, State:State.Name, LaunchTime:LaunchTime}'
```

Investigate relevant CloudTrail activity where necessary:

```bash
aws cloudtrail lookup-events \
  --lookup-attributes AttributeKey=EventSource,AttributeValue=s3.amazonaws.com \
  --start-time "2026-03-06T00:00:00Z" \
  --max-results 20
```

### Step 4 — Take Corrective Action

Depending on the root cause:

1. Stop or terminate unused resources.
2. Revert accidental configuration changes.
3. Correct resource sizing.
4. Apply appropriate cost-allocation tags.
5. Confirm that the unexpected spending has stopped.

Corrective actions should be taken carefully to avoid disrupting legitimate production workloads.

### Step 5 — Document the Incident

Record:

* Anomaly ID
* Detection time
* Affected AWS service
* Root cause
* Estimated impact
* Corrective action
* Resolution time
* Any follow-up actions

If the alert was a false positive, review whether the monitoring threshold or configuration should be adjusted.

---

## 9. Final Verification

The completed solution satisfies the lab success criteria:

* [X] SNS topic created for anomaly notifications
* [X] Email subscription created and confirmed
* [X] All-services anomaly monitor configured
* [X] EC2-specific anomaly monitor configured
* [X] EC2 Cost Category configured/reused
* [X] Immediate all-services subscription configured
* [X] Daily EC2 subscription configured
* [X] Dollar thresholds configured
* [X] Alert frequency options tested
* [X] Monitors verified in the AWS Console
* [X] Subscriptions verified in the AWS Console
* [X] Anomaly history reviewed
* [X] Alert flow documented
* [X] Incident response runbook documented

## Conclusion

AWS Cost Anomaly Detection is now configured to provide proactive visibility into unexpected cloud spending.

The all-services monitor provides broad account-level coverage, while the EC2 monitor provides more focused monitoring of one of the most significant potential cost drivers. Immediate SNS notifications provide rapid awareness of significant anomalies, while the daily EC2 digest provides a lower-noise mechanism for routine monitoring.

This setup allows the team to identify unexpected spending during the billing period rather than discovering the problem after the monthly bill has already been generated.
