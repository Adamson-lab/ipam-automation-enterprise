locals {
  normalized_tags = {
    ManagedBy  = "ipamctl"
    PoolId     = var.ipam_pool_id
    VrfDomain  = var.vrf_domain
    CloudPlane = "aws-ipam"
  }
}

output "aws_ipam_pool_descriptor" {
  description = "Structured descriptor for AWS VPC IPAM pool provisioning"
  value = {
    pool_id             = var.ipam_pool_id
    region              = var.aws_region
    supernet_cidr       = var.supernet_cidr
    default_netmask_len = var.default_netmask_len
    vrf_domain          = var.vrf_domain
    tags                = local.normalized_tags
  }
}
