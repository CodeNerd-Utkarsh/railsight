import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useMemo, useState } from "react";
import { Link, useParams } from "react-router";

import { FindingsPanel, type Lang } from "../components/FindingsPanel";
import { type Bbox, ImageViewer } from "../components/ImageViewer";
import { MissedDefectForm } from "../components/MissedDefectForm";
import { ReviewActions } from "../components/ReviewActions";
import { ID_FLAG } from "../components/RakeStrip";
import { SeverityBadge } from "../components/SeverityBadge";
import {
  ApiError,
  api,
  type CapturedImage,
  type Finding,
  type MissedFindingIn,
  type ReviewIn,
} from "../lib/api";
import { OVERLAY_COLOUR } from "../lib/severity";
import { useActingUser } from "../lib/useActingUser";

export function VehiclePassPage() {
  const { id = "" } = useParams();
  // Keyed so camera/finding selection resets when moving to the previous/next vehicle.
  return <VehiclePass key={id} id={id} />;
}

function VehiclePass({ id }: { id: string }) {
  const [cameraId, setCameraId] = useState<string>();
  const [findingId, setFindingId] = useState<string>();
  const [lang, setLang] = useState<Lang>("en");
  const [showOverlays, setShowOverlays] = useState(true);
  const [drawing, setDrawing] = useState(false);
  const [draft, setDraft] = useState<Bbox | null>(null);
  const [userId] = useActingUser();
  const qc = useQueryClient();
  const { data, isLoading, error } = useQuery({
    queryKey: ["vehicle-pass", id],
    queryFn: () => api.vehiclePass(id),
    refetchInterval: (q) => (q.state.data?.inspected_at ? false : 2000),
  });
  const refresh = () => {
    void qc.invalidateQueries({ queryKey: ["vehicle-pass", id] });
    void qc.invalidateQueries({ queryKey: ["train-pass"] });
    void qc.invalidateQueries({ queryKey: ["train-passes"] });
  };
  const review = useMutation({
    mutationFn: (a: { findingId: string; body: ReviewIn }) => api.reviewFinding(a.findingId, a.body),
    onSuccess: refresh,
  });
  const addMissed = useMutation({
    mutationFn: (body: MissedFindingIn) => api.addMissedFinding(id, body),
    onSuccess: (res) => {
      setDrawing(false);
      setDraft(null);
      setFindingId(res.finding_id);
      refresh();
    },
  });

  const findingsByImage = useMemo(() => {
    const m = new Map<string, Finding[]>();
    for (const f of data?.findings ?? []) {
      if (!f.image_id) continue;
      m.set(f.image_id, [...(m.get(f.image_id) ?? []), f]);
    }
    return m;
  }, [data?.findings]);

  if (isLoading) return <p className="text-slate-500">Loading…</p>;
  if (error || !data)
    return (
      <p className="text-red-600">
        {error instanceof ApiError && error.status === 404
          ? "Vehicle pass not found."
          : "Could not load the vehicle pass."}
      </p>
    );

  const v = data.vehicle;
  // Default view: the camera holding the worst finding, else the first camera.
  const worstImage = data.findings[0]?.image_id;
  const current =
    data.images.find((i) => i.camera_id === cameraId) ??
    data.images.find((i) => i.id === worstImage) ??
    data.images[0];
  const currentFindings = current ? (findingsByImage.get(current.id) ?? []) : [];

  const selectFinding = (f: Finding) => {
    const img = data.images.find((i) => i.id === f.image_id);
    if (img) setCameraId(img.camera_id);
    setFindingId(f.id);
  };

  return (
    <div className="space-y-5">
      <nav className="text-sm text-slate-500" aria-label="Breadcrumb">
        <Link to="/train-passes" className="text-sky-700 hover:underline">
          Train passes
        </Link>{" "}
        ›{" "}
        <Link to={`/train-passes/${data.train_pass_id}`} className="text-sky-700 hover:underline">
          {data.train_no ? `Train ${data.train_no}` : data.train_external_ref}
        </Link>{" "}
        › Vehicle #{v.position}
      </nav>

      <section className="flex flex-wrap items-start justify-between gap-4 rounded-xl border border-slate-200 bg-white p-5">
        <div className="space-y-1">
          <h1 className="text-2xl font-semibold">
            #{v.position} <span className="font-mono">{v.vehicle_no ?? "unidentified"}</span>
            <span className="ml-2 text-base font-normal text-slate-500">
              {v.type_code ?? ""} {v.stock_type ? `· ${v.stock_type}` : ""}
            </span>
          </h1>
          <p className="text-sm text-slate-500">
            {new Date(data.captured_at).toLocaleString("en-IN")} at {data.station_code} · identified
            by <b>{v.id_resolved_by ?? "—"}</b>
            {v.id_flag && <span className="ml-1 text-sky-700">({ID_FLAG[v.id_flag]})</span>} ·
            coverage <b>{v.coverage_pct ?? "—"}%</b> · {data.model_version ?? "not inspected yet"}
          </p>
          <p lang={lang} className="text-sm">
            {lang === "hi" ? v.summary_hi : v.summary_en}
          </p>
        </div>
        <div className="flex flex-col items-end gap-2">
          <span data-testid="vehicle-severity">
            {v.inspected ? <SeverityBadge level={v.severity} /> : "Inspection pending…"}
          </span>
          <div className="flex gap-2 text-sm">
            <Neighbour to={data.previous} label="← Previous" />
            <Neighbour to={data.next} label="Next →" />
          </div>
        </div>
      </section>

      <div className="grid gap-5 lg:grid-cols-[1fr_360px]">
        <section className="space-y-3">
          <div className="flex flex-wrap items-center gap-2" role="tablist" aria-label="Cameras">
            {data.images.map((img) => (
              <CameraTab
                key={img.id}
                img={img}
                active={img.id === current?.id}
                worst={Math.max(0, ...(findingsByImage.get(img.id) ?? []).map((f) => f.severity))}
                onClick={() => {
                  setCameraId(img.camera_id);
                  setFindingId(undefined);
                  setDrawing(false);
                  setDraft(null);
                }}
              />
            ))}
            <button
              type="button"
              disabled={!current?.url || !userId}
              title={userId ? "" : "Choose who you are acting as first"}
              onClick={() => {
                setDrawing((d) => !d);
                setDraft(null);
              }}
              className={`ml-auto rounded-md px-2.5 py-1 text-sm font-medium disabled:opacity-40 ${drawing ? "bg-sky-700 text-white" : "border border-sky-700 text-sky-700 hover:bg-sky-50"}`}
            >
              {drawing ? "Cancel drawing" : "+ Add missed defect"}
            </button>
            <label className="flex items-center gap-2 text-sm text-slate-600">
              <input
                type="checkbox"
                checked={showOverlays}
                onChange={(e) => setShowOverlays(e.target.checked)}
              />
              AI overlays
            </label>
          </div>

          {current && <ViewStatus img={current} />}
          {current?.url ? (
            <ImageViewer
              url={current.url}
              findings={currentFindings}
              selectedId={findingId}
              showOverlays={showOverlays}
              onSelect={setFindingId}
              drawing={drawing}
              onDrawn={setDraft}
            />
          ) : (
            <div className="grid h-[480px] place-items-center rounded-lg bg-slate-200 text-slate-600">
              No image: {current?.failure_reason ?? "not uploaded"}
            </div>
          )}
          {drawing && draft && current && (
            <MissedDefectForm
              busy={addMissed.isPending}
              error={addMissed.error?.message}
              onCancel={() => {
                setDrawing(false);
                setDraft(null);
              }}
              onSubmit={(f) => addMissed.mutate({ ...f, image_id: current.id, geometry: draft })}
            />
          )}
        </section>

        <FindingsPanel
          findings={data.findings}
          images={data.images}
          lang={lang}
          onLang={setLang}
          selectedId={findingId}
          onSelect={selectFinding}
          renderSelected={(f) => (
            <ReviewActions
              // Remount after each new review so the remarks box starts empty again.
              key={`${f.id}:${f.reviews.length}`}
              finding={f}
              canReview={!!userId}
              busy={review.isPending}
              error={review.variables?.findingId === f.id ? review.error?.message : undefined}
              onReview={(body) => review.mutate({ findingId: f.id, body })}
            />
          )}
        />
      </div>
    </div>
  );
}

function CameraTab(props: {
  img: CapturedImage;
  active: boolean;
  worst: number;
  onClick: () => void;
}) {
  const { img, active, worst, onClick } = props;
  const bad = img.quality_ok === false || img.upload_status !== "verified";
  return (
    <button
      type="button"
      role="tab"
      aria-selected={active}
      onClick={onClick}
      className={`flex items-center gap-1.5 rounded-md border px-2.5 py-1 font-mono text-xs ${active ? "border-slate-800 bg-slate-800 text-white" : "border-slate-300 bg-white hover:bg-slate-100"}`}
    >
      <span
        className="size-2.5 rounded-full"
        style={{ background: bad ? OVERLAY_COLOUR[0] : OVERLAY_COLOUR[worst || 1] }}
        aria-hidden
      />
      {img.camera_id}
      {bad && <span className="font-sans">(not inspected)</span>}
    </button>
  );
}

function ViewStatus({ img }: { img: CapturedImage }) {
  if (img.upload_status !== "verified")
    return (
      <p className="rounded-md bg-slate-200 px-3 py-2 text-sm text-slate-700">
        Upload {img.upload_status}: {img.failure_reason ?? "unknown"}. This view counts as{" "}
        <b>Not inspected</b>.
      </p>
    );
  if (img.quality_ok === false)
    return (
      <p className="rounded-md bg-slate-200 px-3 py-2 text-sm text-slate-700">
        Image quality gate failed (wet lens, mud or glare). This view counts as{" "}
        <b>Not inspected</b>: check it manually.
      </p>
    );
  return null;
}

function Neighbour({
  to,
  label,
}: {
  to: { id: string; position: number; severity: number } | null;
  label: string;
}) {
  if (!to) return <span className="rounded-md border border-slate-200 px-2.5 py-1 text-slate-300">{label}</span>;
  return (
    <Link
      to={`/vehicle-passes/${to.id}`}
      className="flex items-center gap-1.5 rounded-md border border-slate-300 bg-white px-2.5 py-1 hover:bg-slate-100"
    >
      <span className="size-2.5 rounded-full" style={{ background: OVERLAY_COLOUR[to.severity] }} aria-hidden />
      {label} <span className="text-slate-400">#{to.position}</span>
    </Link>
  );
}
