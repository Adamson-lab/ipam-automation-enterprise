locals {
  avnm_metadata = {
    ManagedBy  = "ipamctl"
    PoolId     = var.ipam_pool_id
    VrfDomain  = var.vrf_domain
    CloudPlane = "azure-ipam"
  }
}

output "azure_ipam_pool_descriptor" {
  description = "Structured descriptor for Azure Virtual Network Manager IPAM pool"
  value = {
    pool_id       = var.ipam_pool_id
    location      = var.azure_location
    supernet_cidr = var.supernet_cidr
    vrf_domain    = var.vrf_domain
    tags          = local.avnm_metadata
  }
}
