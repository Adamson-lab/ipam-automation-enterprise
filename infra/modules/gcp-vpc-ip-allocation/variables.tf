variable "ipam_pool_id" {
  type        = string
  description = "Canonical IPAM pool identifier"
}

variable "gcp_region" {
  type        = string
  description = "GCP region for internal VPC CIDR range"
}

variable "supernet_cidr" {
  type        = string
  description = "RFC1918 IPv4 CIDR block"
  validation {
    condition     = can(cidrnetmask(var.supernet_cidr))
    error_message = "supernet_cidr must be a valid IPv4 CIDR block."
  }
}

variable "vrf_domain" {
  type        = string
  description = "Shared VPC routing domain"
}
