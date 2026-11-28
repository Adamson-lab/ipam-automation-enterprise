variable "retention_days" {
  type        = number
  description = "Immutable retention period in days for IPAM ledger snapshots and utilization reports"
  default     = 365
  validation {
    condition     = var.retention_days >= 90
    error_message = "retention_days must be at least 90 days for enterprise network compliance."
  }
}
