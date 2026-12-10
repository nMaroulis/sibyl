import { useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowUpRight, Search } from 'lucide-react';
import { Badge, Change, Empty, Panel, PanelTitle } from './ui';
import { number } from '../lib/api';
import {
  date,
  exchangeFootprint,
  monitorURL,
  runName,
  runStatus,
  tone,
} from '../lib/strategy-monitor';
import { StrategyRunFootprint, StrategyRunState } from './strategies/run-state';
import type { Job, Strategy } from '../lib/types';

const runStatuses = ['running', 'paused', 'stopped', 'completed'] as const;
const statusOrder = ['all', ...runStatuses] as const;
type StatusFilter = (typeof statusOrder)[number];

function requiresAttention(job: Job) {
  return (
    !!job.error ||
    !!job.accounting_incomplete ||
    !!Object.keys(job.unvalued_fees ?? {}).length ||
    (!!job.archived_at &&
      job.mode === 'exchange' &&
      (exchangeFootprint(job).outstanding > 0 || exchangeFootprint(job).quantity > 0))
  );
}

/** Searchable entry point for paper and approved exchange runs. */
export function StrategyList({ jobs, catalog }: { jobs: Job[]; catalog: Strategy[] }) {
  const [query, setQuery] = useState('');
  const [status, setStatus] = useState<StatusFilter>('all');
  const [archive, setArchive] = useState('current');
  const visible = jobs.filter(
    (job) =>
      (archive === 'all' ||
        (archive === 'archived'
          ? !!job.archived_at
          : !job.archived_at || requiresAttention(job))) &&
      `${runName(job, catalog)} ${job.parameters.symbol} ${job.account ?? ''} ${job.id}`
        .toLowerCase()
        .includes(query.toLowerCase()),
  );
  const filtered = visible.filter((job) => status === 'all' || job.status === status);
  const rows = [
    ...runStatuses.flatMap((value) => filtered.filter((job) => job.status === value)),
    ...filtered.filter((job) => !runStatuses.some((value) => value === job.status)),
  ];
  return (
    <Panel className="full-panel">
      <PanelTitle
        title="Your strategy runs"
        subtitle="Run status and any exchange orders or holdings they still track"
      />
      <div className="monitor-run-filters" role="group" aria-label="Filter strategy status">
        {statusOrder.map((value) => (
          <button
            key={value}
            type="button"
            aria-pressed={status === value}
            onClick={() => setStatus(value)}
          >
            {value === 'all' ? 'All runs' : runStatus(value)}
            <Badge tone={tone(value)}>
              {value === 'all'
                ? visible.length
                : visible.filter((job) => job.status === value).length}
            </Badge>
          </button>
        ))}
      </div>
      <div className="workspace-controls monitor-list-controls">
        <label className="monitor-search-label">
          Find a run
          <div className="search-field">
            <Search size={14} />
            <input
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Strategy, account, market, or run ID…"
              aria-label="Search strategy runs"
            />
          </div>
        </label>
        <label>
          Run visibility
          <select value={archive} onChange={(event) => setArchive(event.target.value)}>
            <option value="current">Current &amp; settled</option>
            <option value="archived">Archived</option>
            <option value="all">All runs</option>
          </select>
        </label>
      </div>
      {rows.length ? (
        <div className="table-scroll">
          <table className="strategy-runs-table">
            <thead>
              <tr>
                <th>Strategy / market</th>
                <th>Run state</th>
                <th>Exchange orders &amp; holdings</th>
                <th className="monitor-run-secondary">Equity / return</th>
                <th className="monitor-run-secondary">Activity</th>
                <th className="monitor-run-secondary">
                  <span className="sr-only">Open run</span>
                </th>
              </tr>
            </thead>
            <tbody>
              {rows.map((job) => (
                <tr key={job.id}>
                  <td>
                    <Badge
                      tone={
                        job.mode === 'exchange'
                          ? job.environment === 'test'
                            ? 'sand'
                            : 'rose'
                          : job.source === 'demo'
                            ? 'sand'
                            : 'neutral'
                      }
                    >
                      {job.mode === 'exchange'
                        ? `${job.environment === 'test' ? 'Test' : 'Real'} exchange`
                        : job.source === 'demo'
                          ? 'Demo · Paper'
                          : 'Paper'}
                    </Badge>
                    {job.mode === 'exchange' && (
                      <small className="table-subline">{job.account}</small>
                    )}
                    <Link className="monitor-run-name" to={monitorURL(job.id)}>
                      {runName(job, catalog)}
                      <small>
                        {job.parameters.symbol} · {job.parameters.timeframe ?? '1d'} ·{' '}
                        {job.id.slice(0, 8)}
                      </small>
                    </Link>
                  </td>
                  <td>
                    <StrategyRunState job={job} />
                    {job.archived_at && <small className="table-subline">Archived</small>}
                    {requiresAttention(job) && (
                      <small className="table-subline negative">Needs attention</small>
                    )}
                  </td>
                  <td>
                    <StrategyRunFootprint job={job} />
                  </td>
                  <td className="monitor-run-secondary">
                    {number(job.equity, job.parameters.symbol.endsWith('/BTC') ? 6 : 2)}{' '}
                    <small>{job.parameters.symbol.split('/')[1]}</small>
                    <span className="table-subline">
                      {job.mode === 'exchange' ? (
                        'See lifetime performance'
                      ) : (
                        <Change value={(job.equity / job.parameters.capital - 1) * 100} />
                      )}
                    </span>
                  </td>
                  <td className="monitor-run-secondary">
                    Started {date(job.created_at)}
                    <small className="table-subline">Last check {date(job.checked_at)}</small>
                  </td>
                  <td className="monitor-run-secondary">
                    <Link className="button secondary tiny" to={monitorURL(job.id)}>
                      Open monitor <ArrowUpRight size={12} />
                    </Link>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <Empty title={jobs.length ? 'No matching runs' : 'Your first strategy starts here'}>
          {jobs.length
            ? 'Try another market, name, or status filter.'
            : 'Build an idea, then start a paper run or review a connected exchange strategy. Its monitor opens automatically.'}
        </Empty>
      )}
    </Panel>
  );
}
