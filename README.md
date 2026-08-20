# Lab M7.06 - Cost Anomaly Detection Setup
 
## What I Did
- Created SNS topic and email subscription for anomaly alerts
- Configured two Cost Anomaly Detection monitors (all-services + EC2-scoped)
- Set up subscriptions with immediate and daily digest frequencies
- Built response runbook for cost anomaly incidents
 
## Key Findings
- Anomaly detection takes 24+ hours to build an initial spending model
- IMMEDIATE frequency is best for high-impact services like EC2
- Threshold expressions prevent alert fatigue from minor fluctuations
- Combining DIMENSIONAL and CUSTOM monitors gives broad + targeted coverage
 
## Screenshots
- SNS topic and confirmed subscription
- Cost Anomaly Detection monitors in console
- Anomaly subscriptions configuration
- Anomaly history dashboard