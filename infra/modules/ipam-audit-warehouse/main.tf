output "ipam_audit_warehouse_descriptor" {
  value = {
    retention_days = var.retention_days
    worm_locked    = true
  }
}
