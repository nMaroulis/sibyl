import { number } from '../../lib/api';
import { exchangeFootprint, runActivity, runStatus, tone } from '../../lib/strategy-monitor';
import type { Job } from '../../lib/types';
import { Badge } from '../ui';

/** Show the run's lifecycle separately from the worker's current activity. */
export function StrategyRunState({ job }: { job: Job }) {
  return (
    <span className="strategy-run-state">
      <Badge tone={tone(job.status)}>{runStatus(job.status)}</Badge>
      <small>{runActivity(job)}</small>
    </span>
  );
}

/** Describe what an exchange run still tracks, even after its engine stops. */
export function StrategyRunFootprint({ job }: { job: Job }) {
  if (job.mode !== 'exchange') return <span className="strategy-run-footprint">Virtual funds</span>;
  const { outstanding, quantity } = exchangeFootprint(job);
  if (!outstanding && !quantity)
    return <span className="strategy-run-footprint">No outstanding orders or holdings</span>;

  return (
    <span className="strategy-run-footprint">
      {outstanding > 0 && (
        <span className="strategy-run-outstanding">
          {outstanding} outstanding {outstanding === 1 ? 'order' : 'orders'}
        </span>
      )}
      {quantity > 0 && (
        <span>
          {number(quantity, 12)} {job.parameters.symbol.split('/')[0]} owned
          {job.dust_position ? ' · Dust' : ''}
        </span>
      )}
    </span>
  );
}
