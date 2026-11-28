locals {
  gcp_labels = {
    managed_by  = "ipamctl"
    pool_id     = var.ipam_pool_id
    vrf_domain  = var.vrf_domain
    cloud_plane = "gcp-ipam"
  }
}

output "gcp_ipam_pool_descriptor" {
  description = "Structured descriptor for GCP VPC internal IP range allocation"
  value = {
    pool_id       = var.ipam_pool_id
    region        = var.gcp_region
    supernet_cidr = var.supernet_cidr
    vrf_domain    = var.vrf_domain
    labels        = local.gcp_labels
  }
}
