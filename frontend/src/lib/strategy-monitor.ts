import type { Job, Strategy } from './types';
import { number } from './api';

export const monitorURL = (id?: string) =>
  `/strategies?view=monitor${id ? `&job=${encodeURIComponent(id)}` : ''}`;
export const runName = (job: Job, catalog: Strategy[]) =>
  catalog.find((item) => item.id === job.parameters.strategy)?.name ?? job.parameters.strategy;
export const date = (value?: string | null) => (value ? new Date(value).toLocaleString() : '—');
export const formatted = (value: number | null | undefined, digits = 2) =>
  value == null ? '—' : number(value, digits);
export const runStatus = (status: string) =>
  status ? status[0].toUpperCase() + status.slice(1) : 'Unknown';
export const tone = (status: string) =>
  status === 'running'
    ? 'lime'
    : status === 'paused'
      ? 'sand'
      : status === 'completed'
        ? 'purple'
        : 'neutral';

export function runActivity(job: Job) {
  const exchange = job.mode === 'exchange';
  if (job.status === 'paused') return exchange ? 'New orders paused' : 'Evaluation paused';
  if (job.status === 'stopped' || job.status === 'completed')
    return exchange ? 'No new strategy orders' : 'Simulation ended';
  if (job.status !== 'running') return 'Check this run for details';
  if (job.error) return 'Worker reported an issue';
  if (job.execution_state === 'planning_order') return 'Preparing an order';
  if (job.execution_state === 'waiting_cancellation') return 'Waiting for cancellation checks';
  if (job.execution_state === 'waiting_order' || job.unresolved_orders?.length)
    return 'Waiting for order updates';
  return 'Waiting for the next candle close';
}

export function exchangeFootprint(job: Job) {
  const outstanding =
    job.unresolved_orders?.length ??
    job.orders?.filter(
      (order) =>
        !order.strategy_abandoned &&
        !['closed', 'canceled', 'expired', 'rejected'].includes(order.status),
    ).length ??
    0;
  return {
    outstanding: Math.max(outstanding, job.pending ? 1 : 0),
    quantity: job.quantity > 1e-12 ? job.quantity : 0,
  };
}
