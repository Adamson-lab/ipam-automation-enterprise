package ipam.guardrails

import rego.v1

default allow_pool := false
default allow_reservation := false

allow_pool if {
	input.provider in {"aws-ipam", "azure-ipam", "gcp-ipam", "onprem-infoblox"}
	input.environment in {"prod", "staging", "dev", "shared-services", "dmz"}
	input.default_netmask_len >= 16
	input.default_netmask_len <= 28
	is_boolean(input.allow_public_routable)
	is_boolean(input.auto_reclaim_orphans)
}

allow_reservation if {
	input.tier in {"core-transit", "workload-compute", "data-tier", "edge-ingress", "management"}
	input.requested_prefix_len >= 16
	input.requested_prefix_len <= 28
	input.vlan_id >= 1
	input.vlan_id <= 4094
	is_boolean(input.dhcp_enabled)
	is_boolean(input.dns_reverse_zone)
}
