# Enterprise IP Address Management (IPAM) Automation

Multi-cloud and hybrid IP Address Management (IPAM) automation engine across AWS VPC IPAM (`aws-ipam`), Azure Virtual Network Manager (`azure-ipam`), GCP Internal IP Allocation (`gcp-ipam`), and on-premises Infoblox NIOS (`onprem-infoblox`), featuring RFC1918 supernet guardrails, VRF-scoped CIDR overlap detection, largest-first Variable-Length Subnet Masking (VLSM) allocation, provider-specific reserved host IP accounting, automated DHCP scope and BIND reverse-DNS (`in-addr.arpa`) generation, SHA-256 audit ledger chaining, Terraform modules, OPA Rego policies, and implementations across 6 programming languages (Python, Go, Rust, TypeScript, PowerShell, and Bash).

Built and tested on Python 3.11+ (3.12 in container).

## 1. Executive summary

Enterprise networks spanning AWS, Azure, Google Cloud, and on-premises datacenters suffer from overlapping RFC1918 address blocks, fragmented subnet allocations, manual spreadsheet errors, and out-of-sync DHCP/DNS zones. This repository provides a deterministic, code-driven IPAM control plane (`ipamctl`) that validates regional supernet pools (`ipam-pools/*.yaml`) and workload subnet reservations (`ipam-reservations/*.yaml`), detects cross-pool CIDR collisions per VRF routing domain, carves naturally aligned VLSM subnets from largest (`/22`) to smallest (`/27`), deducts cloud-specific reserved host IPs, and compiles unified JSON, CSV, DHCP, and reverse-DNS artifacts backed by a tamper-evident SHA-256 ledger.

## 2. Business context

| Item | Statement |
| --- | --- |
| Problem | Overlapping RFC1918 CIDR blocks across multi-cloud VPCs/VNets, manual VLSM fragmentation, and stale DHCP/DNS records |
| Stakeholders | Cloud network architects, datacenter NetOps engineers, platform/Kubernetes teams, security and audit teams |
| Drivers | Zero-collision VRF address planning, deterministic VLSM subnet carving, automated DDI (DNS/DHCP/IPAM) exports, cryptographic audit trail |
| Constraints | Full validation, VLSM planning, compilation, doctor checks, and unit/benchmark tests run offline with zero cloud credentials |
| Validation scope | RFC1918 enforcement, VRF overlap detection, VLSM alignment, supernet exhaustion checks, DDI exports, ledger tamper checks, and unit tests |

## 3. Architecture at a glance

### 1. Supernet Validation & Largest-First VLSM Carving Pipeline

```mermaid
flowchart LR
    subgraph SupernetCatalog["1. Regional Supernet Catalog (ipam-pools/*.yaml)"]
        P_AWS["pool-aws-prod-use1\n10.10.0.0/16 (vrf-prod-global)"]
        P_AZ["pool-az-prod-weu\n10.20.0.0/16 (vrf-prod-global)"]
        P_GCP["pool-gcp-shared-usc1\n10.30.0.0/16 (vrf-shared-transit)"]
        P_DC["pool-dc1-prod-lagos\n172.24.0.0/16 (vrf-prod-global)"]
    end

    subgraph OverlapGate["2. VRF Overlap & RFC1918 Gate"]
        RFC["RFC1918 Boundary Check\n(10/8, 172.16/12, 192.168/16)"]
        VRF["Cross-Pool VRF Overlap Detector"]
        RFC --> VRF
    end

    subgraph VLSMCarver["3. Largest-First VLSM Subnet Carver"]
        Sort["Sort Reservations by Prefix Length\n(/22 -> /23 -> /24 -> /25 -> /27)"]
        Align["Natural Power-of-2 Boundary Alignment"]
        Reserve["Provider Reserved Host Deduction\n(AWS/Azure=5, GCP=4, Infoblox=3)"]
        Sort --> Align --> Reserve
    end

    P_AWS --> RFC
    P_AZ --> RFC
    P_GCP --> RFC
    P_DC --> RFC
    VRF --> Sort
```

### 2. Validation, Allocation & DDI Compilation Sequence

```mermaid
sequenceDiagram
    autonumber
    participant NetEng as Network Architect
    participant Val as ipamctl Validator
    participant VLSM as VLSM Allocator
    participant DNS_DHCP as DNS & DHCP Exporter
    participant Ledger as IpamAuditLedger

    NetEng->>Val: submit ipam-pools/*.yaml + ipam-reservations/*.yaml
    Val->>Val: verify RFC1918 supernets, VLAN bounds (1..4094), and VRF non-overlap
    alt Overlap or Schema Violation Detected
        Val-->>NetEng: exit 1 with exact VRF CIDR collision report
    else All Pools & Reservations Valid
        Val->>VLSM: carve aligned subnets largest-prefix-first
        VLSM->>DNS_DHCP: emit provider JSONs, CSV matrix, DHCP scopes, BIND PTR zones
        VLSM->>Ledger: chain SHA-256 entry for every pool & subnet
        Ledger-->>NetEng: exit 0 with head_hash and utilization metrics
    end
```

### 3. IPAM Domain Entity-Relationship Model

```mermaid
erDiagram
    IPAM_POOL ||--o{ IPAM_RESERVATION : "carves_subnets_from"
    IPAM_POOL {
        string pool_id PK
        string provider
        string region
        string environment
        string supernet_cidr
        string vrf_domain
    }
    IPAM_RESERVATION {
        string reservation_id PK
        string pool_id FK
        string workload_name
        string tier
        int requested_prefix_len
        int vlan_id
        bool dhcp_enabled
        bool dns_reverse_zone
    }
    ALLOCATED_SUBNET ||--|| IPAM_RESERVATION : "materializes"
    ALLOCATED_SUBNET {
        string allocated_cidr PK
        string gateway_ip
        string dhcp_range_start
        string dhcp_range_end
        int usable_host_ips
        string reverse_dns_zone_name
    }
    IPAM_LEDGER_ENTRY }o--|| ALLOCATED_SUBNET : "attests_sha256"
    IPAM_LEDGER_ENTRY {
        int seq PK
        string prev_hash
        string entry_hash
    }
```

### 4. Multi-Cloud & DDI Artifact Fan-Out Graph

```mermaid
flowchart TD
    subgraph Inputs["Declarative YAML Inputs"]
        Pools["ipam-pools/*.yaml (5 Supernets)"]
        Res["ipam-reservations/*.yaml (8 Workloads)"]
    end

    subgraph Engine["ipamctl Python Allocation & Audit Core"]
        CLI["src/ipamctl/cli.py"]
        Plan["src/ipamctl/planner.py"]
        Chain["ledger/ipam_chain.py"]
        CLI --> Plan --> Chain
    end

    subgraph Artifacts["Compiled Multi-Cloud & DDI Outputs"]
        J1["generated/aws-ipam/*.json"]
        J2["generated/azure-ipam/*.json"]
        J3["generated/gcp-ipam/*.json"]
        J4["generated/onprem-infoblox/*.json"]
        CSV["generated/unified-reports/ipam-allocation-matrix.csv"]
        DHCP["generated/unified-reports/dhcp-scopes.json"]
        BIND["generated/unified-reports/reverse-dns-zones.txt"]
        UTIL["generated/unified-reports/pool-utilization-report.json"]
    end

    Pools --> CLI
    Res --> CLI
    Chain --> J1 & J2 & J3 & J4 & CSV & DHCP & BIND & UTIL
```

### 5. Polyglot Subsystems & Enterprise Terraform Topology

```mermaid
flowchart LR
    subgraph PolyglotModules["Multi-Language IPAM Subsystems"]
        Py["Python: ipamctl CLI, VLSM Planner, Ledger, Unit Tests"]
        Go["Go: src/go_allocator/allocator.go (Binary Bitwise VLSM)"]
        Rs["Rust: src/rust_cidr_trie/trie.rs (Longest-Prefix Match & Disjoint Check)"]
        Ts["TypeScript: src/ts_reconciler/reconciler.ts (Desired vs Observed Drift)"]
        Ps["PowerShell: scripts/verify_ipam_windows.ps1"]
        Sh["Bash: scripts/run_polyglot_ipam.sh"]
    end

    subgraph TerraformModules["Enterprise Terraform IPAM Topology"]
        M_AWS["infra/modules/aws-vpc-ipam"]
        M_AZ["infra/modules/azure-virtual-network-manager"]
        M_GCP["infra/modules/gcp-vpc-ip-allocation"]
        M_DC["infra/modules/onprem-dhcp-dns-sync"]
        M_LOG["infra/modules/ipam-audit-warehouse"]
        Stack["infra/stacks/enterprise-multicloud-ipam"]
        M_AWS & M_AZ & M_GCP & M_DC & M_LOG --> Stack
    end

    Sh --> Py
    Sh -.-> Go & Rs & Ts
```

All 40 unique Mermaid diagrams (5 core architectural views above plus 35 specialized diagrams) are stored under `diagrams/` (`diagrams/cidr-topology/`, `diagrams/allocation-engine/`, `diagrams/dns-dhcp-reconciliation/`, and `diagrams/governance-and-audit/`).

## 4. Key design decisions

| Decision | Choice | Rejected alternative |
| --- | --- | --- |
| Separation of pools & reservations | Distinct `ipam-pools/*.yaml` supernets and `ipam-reservations/*.yaml` workload requests | Hardcoding raw CIDR strings manually per subnet |
| VLSM ordering algorithm | Sort reservations within each pool from smallest prefix length (`/22`) to largest (`/27`) | First-come-first-served allocation causing CIDR fragmentation |
| Provider host overhead | Provider-aware reserved IP deduction (`aws-ipam=5`, `azure-ipam=5`, `gcp-ipam=4`, `onprem-infoblox=3`) | Assuming generic `/30`-style 2-IP overhead across all clouds |
| DDI + Audit artifact suite | Emit per-provider JSONs, unified CSV matrix, DHCP scopes, BIND PTR zones, pool utilization, and SHA-256 ledger | Single flat JSON dump without DHCP/DNS or integrity tracking |

## 5. Scope

- In scope: YAML supernet pool and subnet reservation parsing, RFC1918 compliance validation, VRF-scoped CIDR overlap detection, largest-first VLSM subnet allocation with natural power-of-2 boundary alignment, supernet exhaustion protection, provider-specific reserved IP calculation, DHCP scope and BIND `in-addr.arpa` reverse-DNS zone compilation, SHA-256 ledger verification, 5 Terraform modules + enterprise stack, OPA Rego guardrails, GitHub Actions CI workflow, 6 programming languages, 40 Mermaid diagram files under `diagrams/`, and 48 Markdown documents under `docs/`.
- Out of scope: live AWS VPC IPAM, Azure Virtual Network Manager, GCP Compute Engine, or Infoblox WAPI mutations.

## 6. Technology stack (6 programming languages)

| Language / Component | Location | Responsibility |
| --- | --- | --- |
| Python 3.11+ | `src/ipamctl/`, `ledger/`, `scripts/`, `tests/` | Core CLI (`validate`, `plan`, `compile`), VLSM planner, overlap detector, DDI exporter, SHA-256 ledger, and unit/benchmark suite |
| Go | `src/go_allocator/allocator.go` | High-speed 32-bit binary bitwise VLSM subnet boundary aligner |
| Rust | `src/rust_cidr_trie/trie.rs` | Longest-prefix match (LPM) CIDR lookup and disjoint supernet verifier |
| TypeScript | `src/ts_reconciler/reconciler.ts` | Desired-vs-observed cloud VPC/VNet CIDR drift reconciler |
| PowerShell | `scripts/verify_ipam_windows.ps1` | Automated Windows validation, planning, compilation, doctor, and unit test runner |
| Bash | `scripts/run_polyglot_ipam.sh` | POSIX verification runner across Python and optional Go/Rust/Node toolchains |

## 7. Quick start (zero cloud accounts or live APIs needed)

```bash
git clone https://github.com/Adamson-lab/ipam-automation-enterprise && cd ipam-automation-enterprise
PYTHONPATH=src python3 -m ipamctl.cli validate
PYTHONPATH=src python3 -m ipamctl.cli plan
PYTHONPATH=src python3 -m ipamctl.cli compile
python3 scripts/doctor.py
python3 -m unittest discover -s tests -p "test_*.py" -v
```

## 8. Repository map

| Path | Content |
| --- | --- |
| `ipam-pools/` | 5 regional `/16` supernet pools across `aws-ipam`, `azure-ipam`, `gcp-ipam`, and `onprem-infoblox` |
| `ipam-reservations/` | 8 workload subnet reservations spanning `/22`, `/23`, `/24`, `/25`, and `/27` prefixes |
| `src/ipamctl/` | Python CLI (`cli.py`) and VLSM / overlap / DDI allocation engine (`planner.py`) |
| `src/go_allocator/`, `src/rust_cidr_trie/`, `src/ts_reconciler/` | Go, Rust, and TypeScript IPAM allocation, LPM trie, and drift reconciliation modules |
| `ledger/` | Tamper-evident SHA-256 hash chain (`IpamAuditLedger`) |
| `generated/` | Provider-grouped JSON subnet files plus `unified-reports/` (`ipam-allocation-matrix.csv`, `dhcp-scopes.json`, `reverse-dns-zones.txt`, `pool-utilization-report.json`, `ipam-audit-ledger.json`) |
| `infra/modules/`, `infra/stacks/` | 5 Terraform modules (`aws-vpc-ipam`, `azure-virtual-network-manager`, `gcp-vpc-ip-allocation`, `onprem-dhcp-dns-sync`, `ipam-audit-warehouse`) and enterprise stack |
| `policies/`, `schema/`, `config/`, `templates/` | OPA Rego guardrails, JSON Schemas, system defaults, and BIND zone template |
| `scripts/`, `.github/workflows/` | Doctor check, evidence collector, Windows PowerShell & Bash runners, and GitHub Actions CI |
| `diagrams/`, `docs/` | 40 unique Mermaid `.mmd` diagrams across 4 subdirectories and 48 docs across 8 subdirectories |
| `tests/`, `benchmarks/` | Comprehensive unit, negative overlap/exhaustion, ledger tamper, determinism, and benchmark tests |

## 9. Validation status

| Check | Status | Notes |
| --- | --- | --- |
| Pool & reservation validation, RFC1918 & VRF overlap checks | Tested | Verified via `PYTHONPATH=src python3 -m ipamctl.cli validate` and `tests/test_ipamctl.py` |
| Largest-first VLSM carving, DHCP scopes & BIND PTR compilation | Tested | Verified via `PYTHONPATH=src python3 -m ipamctl.cli compile` |
| SHA-256 audit ledger tamper detection | Tested | Verified via `tests/test_ipamctl.py` |
| Live `terraform validate` / `opa eval` | Not run here | Requires optional `terraform` and `opa` binaries |

## 10. License

MIT — see `LICENSE`, `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, and `SECURITY.md`. Contact: `favouradamson803@gmail.com`.
