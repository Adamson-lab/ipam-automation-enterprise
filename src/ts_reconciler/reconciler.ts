export interface SubnetAllocationRecord {
  reservationId: string;
  provider: string;
  allocatedCidr: string;
  gatewayIp: string;
  vlanId: number;
}

export interface DriftFinding {
  reservationId: string;
  status: "IN_SYNC" | "CIDR_DRIFT" | "MISSING_IN_CLOUD";
  detail: string;
}

export function reconcileDesiredVsObserved(
  desired: SubnetAllocationRecord[],
  observedCidrs: Record<string, string>
): DriftFinding[] {
  return desired.map((item) => {
    const live = observedCidrs[item.reservationId];
    if (!live) {
      return {
        reservationId: item.reservationId,
        status: "MISSING_IN_CLOUD",
        detail: `Expected ${item.allocatedCidr} in ${item.provider}, not found in live state`,
      };
    }
    if (live !== item.allocatedCidr) {
      return {
        reservationId: item.reservationId,
        status: "CIDR_DRIFT",
        detail: `Expected ${item.allocatedCidr}, observed ${live}`,
      };
    }
    return {
      reservationId: item.reservationId,
      status: "IN_SYNC",
      detail: `${item.allocatedCidr} verified on VLAN ${item.vlanId}`,
    };
  });
}

const sampleDesired: SubnetAllocationRecord[] = [
  {
    reservationId: "res-aws-eks-001",
    provider: "aws-ipam",
    allocatedCidr: "10.10.0.0/22",
    gatewayIp: "10.10.0.1",
    vlanId: 110,
  },
  {
    reservationId: "res-az-aks-004",
    provider: "azure-ipam",
    allocatedCidr: "10.20.0.0/22",
    gatewayIp: "10.20.0.1",
    vlanId: 210,
  },
];

const sampleLive: Record<string, string> = {
  "res-aws-eks-001": "10.10.0.0/22",
  "res-az-aks-004": "10.20.0.0/22",
};

for (const finding of reconcileDesiredVsObserved(sampleDesired, sampleLive)) {
  console.log(`ts_reconciler id=${finding.reservationId} status=${finding.status} detail="${finding.detail}"`);
}
