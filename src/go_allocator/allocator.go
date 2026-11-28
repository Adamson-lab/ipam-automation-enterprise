package main

import (
	"encoding/binary"
	"fmt"
	"net"
	"os"
	"sort"
	"strconv"
)

type SubnetRequest struct {
	ID        string
	PrefixLen int
}

type AllocatedBlock struct {
	ID        string
	CIDR      string
	Gateway   string
	HostCount uint32
}

func ipToUint32(ip net.IP) uint32 {
	ip4 := ip.To4()
	return binary.BigEndian.Uint32(ip4)
}

func uint32ToIP(n uint32) net.IP {
	ip := make(net.IP, 4)
	binary.BigEndian.PutUint32(ip, n)
	return ip
}

func allocateVLSM(supernetCIDR string, requests []SubnetRequest) ([]AllocatedBlock, error) {
	_, ipNet, err := net.ParseCIDR(supernetCIDR)
	if err != nil {
		return nil, fmt.Errorf("invalid supernet CIDR %q: %w", supernetCIDR, err)
	}
	ones, bits := ipNet.Mask.Size()
	if bits != 32 {
		return nil, fmt.Errorf("only IPv4 supernets supported")
	}

	sorted := append([]SubnetRequest(nil), requests...)
	sort.Slice(sorted, func(i, j int) bool {
		if sorted[i].PrefixLen != sorted[j].PrefixLen {
			return sorted[i].PrefixLen < sorted[j].PrefixLen
		}
		return sorted[i].ID < sorted[j].ID
	})

	cursor := ipToUint32(ipNet.IP)
	totalSupernetIPs := uint32(1) << uint32(32-ones)
	supernetEnd := cursor + totalSupernetIPs - 1

	var results []AllocatedBlock
	for _, req := range sorted {
		if req.PrefixLen < ones || req.PrefixLen > 30 {
			return nil, fmt.Errorf("invalid prefix /%d for %s", req.PrefixLen, req.ID)
		}
		blockSize := uint32(1) << uint32(32-req.PrefixLen)
		if rem := cursor % blockSize; rem != 0 {
			cursor += blockSize - rem
		}
		if cursor+blockSize-1 > supernetEnd {
			return nil, fmt.Errorf("supernet %s exhausted allocating %s", supernetCIDR, req.ID)
		}
		netIP := uint32ToIP(cursor)
		gwIP := uint32ToIP(cursor + 1)
		results = append(results, AllocatedBlock{
			ID:        req.ID,
			CIDR:      fmt.Sprintf("%s/%d", netIP.String(), req.PrefixLen),
			Gateway:   gwIP.String(),
			HostCount: blockSize - 5,
		})
		cursor += blockSize
	}
	return results, nil
}

func main() {
	supernet := "10.10.0.0/16"
	if len(os.Args) > 1 {
		supernet = os.Args[1]
	}
	prefix := 24
	if len(os.Args) > 2 {
		if v, err := strconv.Atoi(os.Args[2]); err == nil {
			prefix = v
		}
	}
	blocks, err := allocateVLSM(supernet, []SubnetRequest{
		{ID: "eks-workers", PrefixLen: 22},
		{ID: "rds-cluster", PrefixLen: prefix},
		{ID: "tgw-eni", PrefixLen: 27},
	})
	if err != nil {
		fmt.Fprintf(os.Stderr, "error: %v\n", err)
		os.Exit(1)
	}
	for _, b := range blocks {
		fmt.Printf("go_allocator id=%s cidr=%s gw=%s usable_ips=%d\n", b.ID, b.CIDR, b.Gateway, b.HostCount)
	}
}
