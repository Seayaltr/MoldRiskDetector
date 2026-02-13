# MoldGuard IoT Assignment Alignment

## 1. Problem Identification and Research
- Problem: Bathroom humidity remains high after showers, causing mold growth and health/property risks.
- Objective: Detect mold risk in near real time, store historical telemetry, and let users remotely tune thresholds.
- Why IoT + Cloud:
  - IoT device continuously captures local sensor data.
  - Cloud services ingest, persist, secure, and expose data to authenticated users from anywhere.
  - Event-driven processing supports alerts and scalable backend behavior.

## 2. System Design
- Device: Raspberry Pi + Sense HAT (or `sensehat_mock.py` for simulation).
- Network protocol: MQTT over TLS from device to AWS IoT Core.
- Cloud services:
  - AWS IoT Core topic + rule for ingestion.
  - AWS Lambda for transform/API/shadow update.
  - DynamoDB for telemetry storage.
  - SNS for email alerts.
  - API Gateway + Cognito for secure frontend access.
- UI: React dashboard for telemetry and device setting controls.

```mermaid
flowchart LR
    A[Sense HAT Sensors] --> B[Raspberry Pi Device App]
    B -->|MQTT TLS| C[AWS IoT Core]
    C -->|IoT Rule| D[Lambda Ingest]
    D --> E[DynamoDB Telemetry]
    D --> F[SNS Alerts]
    G[React Web App] -->|HTTPS + JWT| H[API Gateway]
    H --> I[Lambda API Get Latest/Range]
    I --> E
    G -->|HTTPS + JWT| J[Lambda API Update Shadow]
    J --> K[AWS IoT Thing Shadow]
    K -->|Delta Topic| B
```

## 3. Prototype Implementation (Evidence in Code)
- Device telemetry + risk logic: `device/mold_guard.py`
- Device simulation: `device/sensehat_mock.py`
- Infrastructure as code: `cloud/cdk/mold_guard_stack.py`
- Ingestion pipeline: `cloud/lambda/ingest_to_dynamo.py`
- Telemetry APIs: `cloud/lambda/api_get_latest.py`, `cloud/lambda/api_get_range.py`
- Remote control via Thing Shadow: `cloud/lambda/api_update_shadow.py`
- Authenticated web UI: `web/src/App.jsx`, `web/src/components/*`, `web/src/auth.js`

## Security and Access Control Implemented
- Cognito-protected API routes in API Gateway.
- Lambda IAM policy for shadow update restricted to configured Thing ARN.
- DynamoDB server-side encryption (AWS managed key).
- Strict validation of shadow update payload keys/ranges in API Lambda.

## Optional Bonus Features Implemented
- Notification alerts via SNS email for sustained/high mold risk.
- Real-time-like visualization via periodic dashboard refresh.

## Demo Flow (for video)
1. Start device locally with mock sensor and show telemetry output.
2. Show cloud ingestion into DynamoDB (latest + historical data).
3. Log in to web app through Cognito.
4. Show dashboard trends and current risk card.
5. Change thresholds in Settings and apply via Thing Shadow.
6. Trigger high-risk condition and show alert path (SNS/email).
