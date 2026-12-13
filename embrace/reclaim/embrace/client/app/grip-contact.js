/**
 * A small, rate-limited correction for one sampled finger pad. The ball
 * stays authoritative. An unreachable pad is left where the pose puts it.
 */
export function contactStep(gap, previous, dt, active) {
  if (!active || !Number.isFinite(gap)) return 0;
  const target = Math.abs(gap) > 0.10
    ? 0
    : Math.max(-0.018, Math.min(0.018, -gap * 0.80));
  const maxChange = Math.max(0, Math.min(dt, 0.05)) * 0.18;
  return previous + Math.max(-maxChange, Math.min(maxChange, target - previous));
}

export function contactPressure(gap, correction, active) {
  if (!active || !Number.isFinite(gap)) return 0;
  const distance = Math.abs(gap + correction);
  return Math.max(0, Math.min(1, 1 - distance / 0.035));
}
