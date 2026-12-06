import type { VehicleInTrain } from "../lib/api";
import { severity } from "../lib/severity";

const ID_FLAG: Record<string, string> = {
  unidentified: "Vehicle not identified",
  invalid_number: "Number failed check-digit validation",
  sources_disagree: "RFID and OCR disagree",
};

type Props = {
  vehicles: VehicleInTrain[];
  selectedId?: string;
  onSelect?: (v: VehicleInTrain) => void;
};

/** The rake as seen by the camera: one block per vehicle, coloured by severity (FR-UI-04). */
export function RakeStrip({ vehicles, selectedId, onSelect }: Props) {
  return (
    <div className="overflow-x-auto pb-2">
      <ol className="flex min-w-max items-end gap-1" aria-label="Rake strip">
        {vehicles.map((v) => {
          const s = severity(v.severity);
          const loco = v.stock_type === "LOCO";
          const title = [
            `#${v.position} ${v.vehicle_no ?? "unknown"}`,
            v.type_code,
            v.inspected ? s.label : "Inspection pending",
            v.id_flag ? ID_FLAG[v.id_flag] : null,
          ]
            .filter(Boolean)
            .join(" · ");
          return (
            <li key={v.id}>
              <button
                type="button"
                title={title}
                aria-label={title}
                aria-pressed={selectedId === v.id}
                onClick={() => onSelect?.(v)}
                className={[
                  "relative flex flex-col items-center justify-between rounded-md px-1 py-1 text-[10px] leading-tight transition",
                  loco ? "h-16 w-20 rounded-l-3xl" : "h-14 w-14",
                  v.inspected ? s.block : "animate-pulse bg-slate-200 text-slate-500",
                  selectedId === v.id ? "outline-3 outline-offset-2 outline-sky-600" : "hover:brightness-110",
                ].join(" ")}
              >
                <span className="font-semibold">{v.position}</span>
                <span className="font-mono opacity-90">{(v.vehicle_no ?? "?").slice(-5)}</span>
                {v.id_flag && (
                  <span
                    className="absolute -top-1.5 -right-1.5 grid size-4 place-items-center rounded-full bg-sky-700 text-[9px] font-bold text-white"
                    aria-hidden
                  >
                    ?
                  </span>
                )}
              </button>
            </li>
          );
        })}
      </ol>
    </div>
  );
}

export { ID_FLAG };
