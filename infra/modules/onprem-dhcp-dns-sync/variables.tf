variable "ipam_pool_id" {
  type        = string
  description = "On-premises Infoblox grid network container identifier"
}

variable "datacenter_site" {
  type        = string
  description = "Datacenter site code"
}

variable "supernet_cidr" {
  type        = string
  description = "RFC1918 IPv4 container CIDR"
}

variable "dns_zone_suffix" {
  type        = string
  description = "Internal forward DNS zone suffix"
  default     = "corp.internal"
}
