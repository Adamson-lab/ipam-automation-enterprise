variable "ipam_pool_id" {
  type        = string
  description = "Canonical IPAM pool identifier"
}

variable "aws_region" {
  type        = string
  description = "Target AWS region for regional IPAM pool allocation"
}

variable "supernet_cidr" {
  type        = string
  description = "RFC1918 IPv4 CIDR block assigned to the regional AWS VPC IPAM pool"
  validation {
    condition     = can(cidrnetmask(var.supernet_cidr))
    error_message = "supernet_cidr must be a valid IPv4 CIDR block."
  }
}

variable "default_netmask_len" {
  type        = number
  description = "Default subnet mask length for automated VPC allocations"
  default     = 24
  validation {
    condition     = var.default_netmask_len >= 16 && var.default_netmask_len <= 28
    error_message = "default_netmask_len must be between /16 and /28."
  }
}

variable "vrf_domain" {
  type        = string
  description = "Routing VRF domain for cross-account RAM sharing"
}
