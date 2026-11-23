# AgentOps Cloud — AWS Deployment Architecture

This document details the enterprise production deployment architecture for AgentOps Cloud on Amazon Web Services (AWS), targeting high availability, tenant isolation, zero-trust network boundaries, and predictable operational costs.

---

## 1. High-Level Architecture Topology

```text
                            INTERNET
                               |
                               v
                     [ AWS Route 53 / DNS ]
                               |
                               v
                [ AWS WAF (Web App Firewall) ]
                  (DDoS, Rate Limits, SQLi)
                               |
                               v
               [ Application Load Balancer (ALB) ]
               /                                \
         Path: /*                         Path: /api/*, /docs
             /                                    \
   [ Target Group: Frontend ]             [ Target Group: Backend ]
            |                                         |
            v                                         v
   +---------------------------------------------------------+
   |             AWS ECS FARGATE CLUSTER                     |
   |                                                         |
   |  [ Next.js Frontend Tasks ]       [ FastAPI Backend ]   |
   |      (2x AZ Replicas)               (2x AZ Replicas)    |
   |                                              |          |
   |                                    [ Worker Tasks ]     |
   |                                      (Auto-scaling)     |
   +---------------------------------------------------------+
                    |                        |
                    v                        v
        [ Amazon ElastiCache ]       [ Amazon RDS PostgreSQL ]
           (Redis 7.1 Cluster)       (Postgres 17 + pgvector)
             - Job Queue                 - Multi-Tenant Relational Data
             - Token Bucket Limits       - Vector Embeddings (RAG)
             - Pub/Sub Tracing           - Row-Level Security
```

---

## 2. Component Specifications

### 2.1 Networking & Isolation
- **VPC Configuration**: Dual Availability Zone VPC across private and public subnets.
- **Public Subnet**: Application Load Balancer only.
- **Private App Subnet**: ECS Fargate container instances running Next.js and FastAPI without direct public IP addresses.
- **Private Data Subnet**: RDS PostgreSQL and ElastiCache Redis, accessible only via security groups tied to ECS tasks.
- **NAT Gateways**: Outbound egress for ECS containers to connect securely to Google Gemini API endpoints.

### 2.2 Container Orchestration (AWS ECS Fargate)
- **Engine**: Serverless Fargate tasks (no EC2 management overhead, automated patching).
- **Auto-scaling**: 
  - Backend API: Scales on Target Response Time (<200ms) or CPU > 70%.
  - Worker Pool: Scales on Redis queue depth (`agentops:jobs` queue length).
- **Secrets Management**: Integration with **AWS Secrets Manager** and **AWS SSM Parameter Store** injects `GOOGLE_API_KEY`, `DATABASE_URL`, and `JWT_SECRET_KEY` into runtime environment without baking secrets into images.

### 2.3 Data Storage
- **Amazon RDS for PostgreSQL 17**:
  - `pgvector` extension enabled for semantic similarity embeddings.
  - Multi-AZ replication enabled for production disaster recovery (RPO < 5 min, RTO < 2 min).
  - Encrypted at rest via AWS KMS (Customer Managed Key).
- **Amazon S3**:
  - Document bucket for raw tenant uploads (`.txt`, `.pdf`, `.md`).
  - S3 Server-Side Encryption (SSE-KMS).
  - Pre-signed URLs for tenant-scoped, tamper-proof downloads.

---

## 3. Cost Driver Breakdown (Monthly Estimate - Production Tier)

| Service | Configuration | Estimated Cost / Month |
| :--- | :--- | :--- |
| **AWS ECS Fargate** | 4 Tasks (2 Backend, 2 Frontend) 0.5 vCPU, 1GB RAM | ~$35.00 |
| **Amazon RDS PostgreSQL** | `db.t4g.medium` Multi-AZ, 50GB gp3 storage | ~$75.00 |
| **Amazon ElastiCache Redis** | `cache.t4g.micro` single node | ~$15.00 |
| **Application Load Balancer** | 1 ALB + LCU usage | ~$22.00 |
| **NAT Gateways** | 1 NAT Gateway (Dev/Staging) or 2 (Prod) | ~$32.00 - $64.00 |
| **Data Transfer & CloudWatch** | Structured JSON logs + Metric alarms | ~$12.00 |
| **Total Estimated AWS Cost** | | **~$191.00 - $223.00 / month** |

*Note: AI Model API costs (Google Gemini 3.8 Flash) are billed on token consumption directly via Google Cloud / AI Studio ($0.075 / 1M input tokens, $0.30 / 1M output tokens).*

---

## 4. Disaster Recovery & Zero-Trust Security Checklist

1. **Defense-in-Depth Multi-Tenancy**:
   - Application-level scoping (`WHERE org_id = :org_id`) checked on every database query.
   - Session tokens bound to User ID and Org Memberships.
   - Cross-tenant requests are unconditionally rejected with `403 Forbidden`.
2. **LLM Sandboxing & SSRF Mitigation**:
   - Outbound tools only connect to allowlisted internal functions or verified customer API endpoints.
   - RFC1918 internal addresses (`127.0.0.1`, `10.0.0.0/8`, `192.168.0.0/16`, AWS IMDS `169.254.169.254`) blocked by tool parameter validators.
3. **Automated Backup Strategy**:
   - Automated RDS snapshots retained for 30 days with point-in-time recovery (PITR).
   - Redis AOF (Append-Only File) persistence enabled for background job state recovery.
