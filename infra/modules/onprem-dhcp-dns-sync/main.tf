output "onprem_ipam_container_descriptor" {
  description = "Structured descriptor for Infoblox NIOS / ISC-KEA DHCP and BIND DNS sync"
  value = {
    pool_id         = var.ipam_pool_id
    datacenter_site = var.datacenter_site
    supernet_cidr   = var.supernet_cidr
    dns_zone_suffix = var.dns_zone_suffix
  }
}
