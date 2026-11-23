variable "aws_region" {
  type        = string
  default     = "us-east-1"
  description = "AWS region for deployment"
}

variable "environment" {
  type        = string
  default     = "production"
  description = "Deployment environment name"
}

variable "db_password" {
  type        = string
  sensitive   = true
  description = "PostgreSQL master password"
}

variable "google_api_key" {
  type        = string
  sensitive   = true
  description = "Google Gemini API key"
}

variable "jwt_secret_key" {
  type        = string
  sensitive   = true
  description = "JWT Secret encryption key"
}
