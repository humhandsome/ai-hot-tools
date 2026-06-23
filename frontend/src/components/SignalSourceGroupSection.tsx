import { useState } from "react";
import { SignalSourceGroup } from "../types";
import { collectionTimeFormatter, maxVisibleSignalsPerSource } from "../utils";

export function SignalSourceGroupSection({
  sourceGroup,
  onSelectSignal
}: {
  sourceGroup: SignalSourceGroup;
  onSelectSignal: (signalId: number) => void;
}) {
  const [isExpanded, setIsExpanded] = useState(false);
  const hiddenSignalCount = Math.max(0, sourceGroup.signals.length - maxVisibleSignalsPerSource);
  const visibleSignals = isExpanded
    ? sourceGroup.signals
    : sourceGroup.signals.slice(0, maxVisibleSignalsPerSource);

  return (
    <section className="signal-source-group">
      <div className="signal-source-heading">
        <h4>{sourceGroup.sourceName}</h4>
        <span>{`${sourceGroup.signals.length} 条`}</span>
      </div>
      <ul className="signal-items">
        {visibleSignals.map((signal) => (
          <li key={signal.signal_id}>
            <div>
              <strong>{signal.title}</strong>
              <span>{`采集于 ${collectionTimeFormatter.format(new Date(signal.first_observed_at))}`}</span>
            </div>
            <button
              type="button"
              aria-label={`查看详情 ${signal.title}`}
              onClick={() => onSelectSignal(signal.signal_id)}
            >
              查看详情
            </button>
          </li>
        ))}
      </ul>
      {hiddenSignalCount > 0 ? (
        <button
          type="button"
          className="signal-source-toggle"
          aria-expanded={isExpanded}
          onClick={() => setIsExpanded((current) => !current)}
        >
          {isExpanded ? "收起" : `展开剩余 ${hiddenSignalCount} 条`}
        </button>
      ) : null}
    </section>
  );
}
