use std::env;

#[derive(Clone, Debug)]
struct CidrNode {
    label: String,
    network: u32,
    prefix_len: u8,
}

impl CidrNode {
    fn mask(&self) -> u32 {
        if self.prefix_len == 0 {
            0
        } else {
            u32::MAX << (32 - self.prefix_len)
        }
    }

    fn overlaps(&self, other: &CidrNode) -> bool {
        let min_prefix = self.prefix_len.min(other.prefix_len);
        let common_mask = if min_prefix == 0 {
            0
        } else {
            u32::MAX << (32 - min_prefix)
        };
        (self.network & common_mask) == (other.network & common_mask)
    }

    fn contains(&self, ip: u32) -> bool {
        (ip & self.mask()) == (self.network & self.mask())
    }
}

fn parse_ipv4(s: &str) -> Result<u32, String> {
    let parts: Vec<&str> = s.split('.').collect();
    if parts.len() != 4 {
        return Err(format!("invalid IPv4 address: {}", s));
    }
    let mut out: u32 = 0;
    for part in parts {
        let octet: u8 = part.parse().map_err(|_| format!("invalid octet in {}", s))?;
        out = (out << 8) | (octet as u32);
    }
    Ok(out)
}

fn main() {
    let args: Vec<String> = env::args().collect();
    let probe_str = args.get(1).map(|s| s.as_str()).unwrap_or("10.10.2.45");
    let probe_ip = parse_ipv4(probe_str).unwrap_or(0x0a0a022d);

    let nodes = vec![
        CidrNode {
            label: "pool-aws-prod-use1".to_string(),
            network: parse_ipv4("10.10.0.0").unwrap(),
            prefix_len: 16,
        },
        CidrNode {
            label: "res-aws-eks-001".to_string(),
            network: parse_ipv4("10.10.0.0").unwrap(),
            prefix_len: 22,
        },
        CidrNode {
            label: "pool-az-prod-weu".to_string(),
            network: parse_ipv4("10.20.0.0").unwrap(),
            prefix_len: 16,
        },
    ];

    let mut matched = "UNALLOCATED";
    let mut best_prefix: u8 = 0;
    for node in &nodes {
        if node.contains(probe_ip) && node.prefix_len >= best_prefix {
            best_prefix = node.prefix_len;
            matched = &node.label;
        }
    }

    let disjoint = !nodes[0].overlaps(&nodes[2]);
    println!(
        "rust_cidr_trie probe={} lpm_match={} prefix=/{} cross_cloud_disjoint={}",
        probe_str, matched, best_prefix, disjoint
    );
}
