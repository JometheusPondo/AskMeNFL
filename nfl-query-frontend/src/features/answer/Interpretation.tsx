import type { Chip } from '@/api/contract';

interface InterpretationProps {
  chips: Chip[];
  onAdjust: (chip: Chip) => void;
}

// How the question was understood. Clicking a chip starts a follow-up so a wrong reading is a quick fix.
export function Interpretation({ chips, onAdjust }: InterpretationProps) {
  if (chips.length === 0) return null;

  return (
    <ul className="flex flex-wrap gap-2" aria-label="How the question was read">
      {chips.map((chip) => (
        <li key={`${chip.label}:${chip.value}`}>
          <button
            type="button"
            onClick={() => onAdjust(chip)}
            title={`Change ${chip.label.toLowerCase()}`}
            className="inline-flex items-center gap-1.5 rounded-full border border-border bg-surface-2 px-3 py-1 text-xs hover:border-accent"
          >
            <span className="text-muted">{chip.label}</span>
            <span className="font-medium text-text">{chip.value}</span>
          </button>
        </li>
      ))}
    </ul>
  );
}
