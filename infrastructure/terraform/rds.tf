# ─── Amazon RDS for PostgreSQL with pgvector ───

resource "aws_security_group" "rds" {
  name        = "agentops-${var.environment}-rds-sg"
  description = "Database security group"
  vpc_id      = module.vpc.vpc_id

  ingress {
    description     = "PostgreSQL from ECS"
    from_port       = 5432
    to_port         = 5432
    protocol        = "tcp"
    security_groups = [aws_security_group.ecs.id]
  }

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
}

resource "aws_db_subnet_group" "main" {
  name       = "agentops-${var.environment}-db-subnets"
  subnet_ids = module.vpc.private_subnets
}

resource "aws_db_instance" "postgres" {
  identifier        = "agentops-${var.environment}-db"
  allocated_storage = 20
  max_allocated_storage = 100
  engine            = "postgres"
  engine_version    = "17"
  instance_class    = "db.t4g.medium"
  db_name           = "agentops_db"
  username          = "agentops"
  password          = var.db_password

  db_subnet_group_name   = aws_db_subnet_group.main.name
  vpc_security_group_ids = [aws_security_group.rds.id]

  skip_final_snapshot = var.environment != "production"
  storage_encrypted   = true
  deletion_protection = var.environment == "production"

  parameters {
    name  = "shared_preload_libraries"
    value = "vector"
  }
}
