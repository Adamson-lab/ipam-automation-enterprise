variable "ipam_pool_id" {
  type        = string
  description = "Canonical IPAM pool identifier"
}

variable "azure_location" {
  type        = string
  description = "Azure region for AVNM IPAM pool"
}

variable "supernet_cidr" {
  type        = string
  description = "RFC1918 IPv4 address space prefix"
  validation {
    condition     = can(cidrnetmask(var.supernet_cidr))
    error_message = "supernet_cidr must be a valid IPv4 CIDR block."
  }
}

variable "vrf_domain" {
  type        = string
  description = "Enterprise routing VRF domain"
}
