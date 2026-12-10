import { useEffect, useRef, useState, type FormEvent } from 'react';
import { Activity, ArrowUpRight, KeyRound, Save } from 'lucide-react';
import { useLocation } from 'react-router-dom';
import { api, post } from '../lib/api';
import { useResource } from '../lib/hooks';
import type { AssetFeedConnection } from '../lib/types';
import { NewsSourceMark } from './news-source-mark';
import { Badge, ErrorState, Loading, Panel, useToast } from './ui';

const path = '/settings/news/assetfeed';

type ConnectionCheck = { ok: boolean; message: string };

export function AssetFeedSettings({ demo }: { demo: boolean }) {
  const resource = useResource<AssetFeedConnection>(path);
  if (resource.error) return <ErrorState message={resource.error} retry={resource.retry} />;
  if (!resource.data) return <Loading />;
  return <AssetFeedForm initial={resource.data} demo={demo} />;
}

function AssetFeedForm({ initial, demo }: { initial: AssetFeedConnection; demo: boolean }) {
  const { hash } = useLocation();
  const form = useRef<HTMLFormElement>(null);
  const [saved, setSaved] = useState(initial);
  const [enabled, setEnabled] = useState(initial.enabled);
  const [key, setKey] = useState('');
  const [busy, setBusy] = useState<'save' | 'check' | 'remove'>();
  const [feedback, setFeedback] = useState<ConnectionCheck>();
  const toast = useToast();
  const trimmedKey = key.trim();
  const dirty = enabled !== saved.enabled || Boolean(trimmedKey);

  useEffect(() => {
    if (hash === '#crowd-attention') {
      form.current?.scrollIntoView({ block: 'start' });
      form.current?.focus({ preventScroll: true });
    }
  }, [hash]);

  function apply(result: AssetFeedConnection, message: string) {
    setSaved(result);
    setEnabled(result.enabled);
    setKey('');
    toast(message);
  }

  async function save(event: FormEvent) {
    event.preventDefault();
    setBusy('save');
    setFeedback(undefined);
    try {
      const result = await post<AssetFeedConnection>(path, {
        enabled,
        ...(trimmedKey ? { api_key: trimmedKey } : {}),
      });
      apply(result, 'Crowd attention settings saved.');
    } catch (reason) {
      setFeedback({ ok: false, message: (reason as Error).message });
    } finally {
      setBusy(undefined);
    }
  }

  async function check() {
    setBusy('check');
    setFeedback(undefined);
    try {
      setFeedback(await post<ConnectionCheck>(`${path}/check`));
    } catch (reason) {
      setFeedback({ ok: false, message: (reason as Error).message });
    } finally {
      setBusy(undefined);
    }
  }

  async function remove() {
    setBusy('remove');
    setFeedback(undefined);
    try {
      const result = await api<AssetFeedConnection>(`${path}/key`, { method: 'DELETE' });
      apply(result, 'AssetFeed key removed and crowd attention switched off.');
    } catch (reason) {
      setFeedback({ ok: false, message: (reason as Error).message });
    } finally {
      setBusy(undefined);
    }
  }

  return (
    <form
      ref={form}
      id="crowd-attention"
      aria-label="Crowd attention"
      tabIndex={-1}
      onSubmit={save}
    >
      <Panel className="full-panel assetfeed-settings">
        <div className="panel-title">
          <div className="assetfeed-heading">
            <NewsSourceMark source="assetfeed" />
            <div>
              <h2>AssetFeed crowd attention</h2>
              <p>
                The AssetFeed API tracks how often a coin is mentioned in public discussions and
                scores the tone of those posts. Ask Reporter about spikes in attention or shifts in
                sentiment.
              </p>
            </div>
          </div>
          <div className="news-api-heading-actions">
            <Badge tone={saved.enabled && !demo ? 'lime' : 'neutral'}>
              {saved.enabled ? (demo ? 'Paused in Demo' : 'Enabled') : 'Off'}
            </Badge>
            <a
              className="text-link"
              href="https://assetfeed.com/api-keys"
              target="_blank"
              rel="noreferrer"
            >
              Get an API key <ArrowUpRight size={12} aria-hidden="true" />
            </a>
          </div>
        </div>
        <div className="source-api-fields">
          <label>
            {saved.key_source === 'vault' ? 'Replace AssetFeed API key' : 'AssetFeed API key'}
            <input
              type="password"
              autoComplete="new-password"
              value={key}
              maxLength={1024}
              disabled={Boolean(busy)}
              onChange={(event) => {
                setKey(event.currentTarget.value);
                setFeedback(undefined);
              }}
              placeholder={saved.key_source === 'vault' ? 'Enter a new key' : 'Enter your key'}
            />
          </label>
          <label className="assetfeed-enable">
            <span>Enable crowd attention for Reporter</span>
            <input
              role="switch"
              type="checkbox"
              checked={enabled}
              disabled={Boolean(busy)}
              onChange={(event) => {
                setEnabled(event.currentTarget.checked);
                setFeedback(undefined);
              }}
            />
          </label>
        </div>
        <div className="source-key-note assetfeed-note">
          <KeyRound size={14} aria-hidden="true" />
          <p>
            {saved.key_source === 'vault' ? 'Key saved · ' : ''}
            {saved.key_source === 'environment'
              ? 'A key is configured on the server.'
              : 'Keys are encrypted in Sibyl’s local vault.'}
            {demo && ' Switch to public news sources to check or use this connection.'}
            <span className="assetfeed-env-note">
              You can also set <code>SIBYL_ASSETFEED_API_KEY</code> in the backend’s{' '}
              <code>.env</code> and restart Sibyl. A key saved here takes precedence.
            </span>
          </p>
        </div>
        <div className="assetfeed-actions">
          <button className="button primary" type="submit" disabled={Boolean(busy) || !dirty}>
            <Save size={14} aria-hidden="true" />
            {busy === 'save' ? 'Saving…' : 'Save connection'}
          </button>
          <button
            className="button"
            type="button"
            disabled={Boolean(busy) || dirty || demo || !saved.enabled || !saved.key_source}
            onClick={() => void check()}
          >
            <Activity size={14} aria-hidden="true" />
            {busy === 'check' ? 'Checking…' : 'Check connection'}
          </button>
          {saved.key_source === 'vault' && (
            <button
              className="button danger"
              type="button"
              disabled={Boolean(busy)}
              onClick={() => void remove()}
            >
              {busy === 'remove' ? 'Removing…' : 'Remove saved key'}
            </button>
          )}
        </div>
        {feedback && (
          <p className={`assetfeed-feedback${feedback.ok ? '' : ' error-message'}`} role="status">
            {feedback.message}
          </p>
        )}
      </Panel>
    </form>
  );
}
