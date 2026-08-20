# lambda_function.py
import json
import boto3
from datetime import datetime, timedelta
 
ce_client = boto3.client('ce')
sns_client = boto3.client('sns')
ENRICHED_TOPIC_ARN = "arn:aws:sns:us-east-1:ACCOUNT_ID:cost-anomaly-enriched"
 
def lambda_handler(event, context):
    for record in event['Records']:
        message = json.loads(record['Sns']['Message'])
        anomaly_id = message.get('anomalyId', 'unknown')
        root_cause = message.get('rootCauses', [])
 
        end_date = datetime.utcnow().strftime('%Y-%m-%d')
        start_date = (datetime.utcnow() - timedelta(days=7)).strftime('%Y-%m-%d')
 
        cost_response = ce_client.get_cost_and_usage(
            TimePeriod={'Start': start_date, 'End': end_date},
            Granularity='DAILY',
            Metrics=['BlendedCost'],
            GroupBy=[{'Type': 'DIMENSION', 'Key': 'SERVICE'}]
        )
 
        top_services = []
        for result in cost_response['ResultsByTime']:
            for group in result['Groups']:
                service = group['Keys'][0]
                amount = float(group['Metrics']['BlendedCost']['Amount'])
                if amount > 1.0:
                    top_services.append(f"  - {service}: ${amount:.2f}")
 
        enriched_message = (
            f"COST ANOMALY DETECTED\n"
            f"{'=' * 40}\n"
            f"Anomaly ID: {anomaly_id}\n"
            f"Detection Time: {datetime.utcnow().isoformat()}\n\n"
            f"Root Causes:\n"
        )
        for cause in root_cause:
            enriched_message += f"  - Service: {cause.get('service', 'N/A')}\n"
            enriched_message += f"    Region: {cause.get('region', 'N/A')}\n"
            enriched_message += f"    Usage Type: {cause.get('usageType', 'N/A')}\n"
 
        enriched_message += f"\nTop Services (Last 7 Days):\n"
        enriched_message += "\n".join(top_services[:10])
        enriched_message += f"\n\nAction Required: Review in Cost Anomaly Detection console"
 
        sns_client.publish(
            TopicArn=ENRICHED_TOPIC_ARN,
            Subject=f"[ENRICHED] Cost Anomaly {anomaly_id}",
            Message=enriched_message
        )
 
    return {'statusCode': 200}