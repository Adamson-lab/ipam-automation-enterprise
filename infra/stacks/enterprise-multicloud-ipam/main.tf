terraform {
  required_version = ">= 1.6.0"
}

module "aws_prod_east" {
  source              = "../../modules/aws-vpc-ipam"
  ipam_pool_id        = "pool-aws-prod-use1"
  aws_region          = "us-east-1"
  supernet_cidr       = "10.10.0.0/16"
  default_netmask_len = 24
  vrf_domain          = "vrf-prod-global"
}

module "azure_prod_weu" {
  source         = "../../modules/azure-virtual-network-manager"
  ipam_pool_id   = "pool-az-prod-weu"
  azure_location = "westeurope"
  supernet_cidr  = "10.20.0.0/16"
  vrf_domain     = "vrf-prod-global"
}

module "gcp_shared_central" {
  source        = "../../modules/gcp-vpc-ip-allocation"
  ipam_pool_id  = "pool-gcp-shared-usc1"
  gcp_region    = "us-central1"
  supernet_cidr = "10.30.0.0/16"
  vrf_domain    = "vrf-shared-transit"
}

module "onprem_dc1" {
  source          = "../../modules/onprem-dhcp-dns-sync"
  ipam_pool_id    = "pool-dc1-prod-lagos"
  datacenter_site = "dc1-lagos"
  supernet_cidr   = "172.24.0.0/16"
}

module "audit_warehouse" {
  source         = "../../modules/ipam-audit-warehouse"
  retention_days = 365
}

output "enterprise_ipam_topology" {
  value = {
    aws     = module.aws_prod_east.aws_ipam_pool_descriptor
    azure   = module.azure_prod_weu.azure_ipam_pool_descriptor
    gcp     = module.gcp_shared_central.gcp_ipam_pool_descriptor
    onprem  = module.onprem_dc1.onprem_ipam_container_descriptor
    storage = module.audit_warehouse.ipam_audit_warehouse_descriptor
  }
}
