import OpenSeadragon from "openseadragon";
import { useEffect, useRef, useState } from "react";

import type { Finding } from "../lib/api";
import { OVERLAY_COLOUR, humanise } from "../lib/severity";

type Props = {
  url: string;
  findings: Finding[];
  selectedId?: string;
  showOverlays: boolean;
  onSelect: (id: string) => void;
  /** Draw mode: drag on the image to mark a missed defect. */
  drawing?: boolean;
  onDrawn?: (box: Bbox) => void;
};

export type Bbox = { type: "bbox"; x: number; y: number; w: number; h: number };

const clamp01 = (n: number) => Math.min(1, Math.max(0, n));

function bboxOf(f: Finding): Bbox | null {
  const g = f.geometry as Partial<Bbox>;
  return g?.type === "bbox" && [g.x, g.y, g.w, g.h].every((n) => typeof n === "number")
    ? (g as Bbox)
    : null;
}

/** Deep-zoom image with AI findings drawn as boxes in normalised image coordinates. */
export function ImageViewer(props: Props) {
  const { url, findings, selectedId, showOverlays, onSelect, drawing = false, onDrawn } = props;
  const host = useRef<HTMLDivElement>(null);
  const viewerRef = useRef<OpenSeadragon.Viewer | null>(null);
  const overlays = useRef(new Map<string, { el: HTMLElement; rect: OpenSeadragon.Rect }>());
  const onSelectRef = useRef(onSelect);
  const onDrawnRef = useRef(onDrawn);
  const drawingRef = useRef(drawing);
  const draftRef = useRef<HTMLElement | null>(null);
  const [ready, setReady] = useState(false);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    onSelectRef.current = onSelect;
    onDrawnRef.current = onDrawn;
  }, [onSelect, onDrawn]);

  // Draw mode: stop panning, and clear the draft box when draw mode ends.
  useEffect(() => {
    drawingRef.current = drawing;
    const viewer = viewerRef.current;
    if (!viewer) return;
    viewer.setMouseNavEnabled(!drawing);
    if (!drawing && draftRef.current) {
      viewer.removeOverlay(draftRef.current);
      draftRef.current = null;
    }
  }, [drawing, ready]);

  // (Re)create the viewer when the image changes.
  useEffect(() => {
    if (!host.current) return;
    const viewer = OpenSeadragon({
      element: host.current,
      tileSources: { type: "image", url },
      // Images come from presigned S3 URLs on another origin. The WebGL drawer needs CORS
      // textures; the canvas drawer can display them without bucket CORS configuration.
      drawer: "canvas",
      showNavigationControl: false,
      gestureSettingsMouse: { clickToZoom: false, dblClickToZoom: true },
      maxZoomPixelRatio: 4,
      visibilityRatio: 0.8,
      animationTime: 0.4,
    });
    viewerRef.current = viewer;
    const boxes = overlays.current;
    viewer.addHandler("open", () => {
      const item = viewer.world.getItemAt(0);
      const size = item.getContentSize();
      for (const f of findings) {
        const b = bboxOf(f);
        if (!b) continue;
        const rect = item.imageToViewportRectangle(
          b.x * size.x,
          b.y * size.y,
          b.w * size.x,
          b.h * size.y,
        );
        const el = document.createElement("button");
        el.type = "button";
        el.className = "rs-overlay";
        el.style.setProperty("--c", OVERLAY_COLOUR[f.severity] ?? OVERLAY_COLOUR[0]);
        el.setAttribute("aria-label", `${humanise(f.component)}: ${humanise(f.defect_type)}`);
        el.dataset.label = `${humanise(f.component)} · ${humanise(f.defect_type)}`;
        new OpenSeadragon.MouseTracker({
          element: el,
          clickHandler: () => onSelectRef.current(f.id),
        });
        viewer.addOverlay({ element: el, location: rect });
        boxes.set(f.id, { el, rect });
      }
      setReady(true);
    });
    viewer.addHandler("open-failed", () => setFailed(true));

    let start: OpenSeadragon.Point | null = null;
    let current: OpenSeadragon.Rect | null = null;
    const rectFrom = (a: OpenSeadragon.Point, b: OpenSeadragon.Point) =>
      new OpenSeadragon.Rect(
        Math.min(a.x, b.x),
        Math.min(a.y, b.y),
        Math.abs(a.x - b.x),
        Math.abs(a.y - b.y),
      );
    const drawTracker = new OpenSeadragon.MouseTracker({
      element: viewer.canvas,
      pressHandler: (e) => {
        if (!drawingRef.current) return;
        start = viewer.viewport.viewerElementToViewportCoordinates(e.position);
        if (!draftRef.current) {
          const el = document.createElement("div");
          el.className = "rs-overlay rs-draft";
          el.style.setProperty("--c", "#0284c7");
          el.dataset.label = "Missed defect";
          draftRef.current = el;
          viewer.addOverlay({ element: el, location: new OpenSeadragon.Rect(start.x, start.y, 0, 0) });
        }
      },
      dragHandler: (e) => {
        if (!drawingRef.current || !start || !draftRef.current) return;
        current = rectFrom(start, viewer.viewport.viewerElementToViewportCoordinates(e.position));
        viewer.updateOverlay(draftRef.current, current);
      },
      releaseHandler: () => {
        if (!drawingRef.current || !start || !current) return;
        const item = viewer.world.getItemAt(0);
        const size = item.getContentSize();
        const r = item.viewportToImageRectangle(current);
        const x = clamp01(r.x / size.x);
        const y = clamp01(r.y / size.y);
        const w = Math.min(1 - x, r.width / size.x);
        const h = Math.min(1 - y, r.height / size.y);
        start = null;
        current = null;
        if (w > 0.005 && h > 0.005) onDrawnRef.current?.({ type: "bbox", x, y, w, h });
      },
    });
    return () => {
      drawTracker.destroy();
      draftRef.current = null;
      boxes.clear();
      viewer.destroy();
      viewerRef.current = null;
      setReady(false);
      setFailed(false);
    };
  }, [url, findings]);

  // Selection + visibility.
  useEffect(() => {
    for (const [id, { el }] of overlays.current) {
      el.classList.toggle("rs-selected", id === selectedId);
    }
    const sel = selectedId ? overlays.current.get(selectedId) : undefined;
    const viewer = viewerRef.current;
    if (ready && sel && viewer) {
      const pad = Math.max(sel.rect.width, sel.rect.height) * 1.5;
      viewer.viewport.fitBoundsWithConstraints(
        new OpenSeadragon.Rect(sel.rect.x - pad, sel.rect.y - pad, sel.rect.width + 2 * pad, sel.rect.height + 2 * pad),
      );
    }
  }, [selectedId, ready]);

  return (
    <div className="relative h-[480px] overflow-hidden rounded-lg bg-slate-900">
      <div
        ref={host}
        className={`absolute inset-0 ${showOverlays ? "" : "rs-hide-overlays"} ${drawing ? "cursor-crosshair" : ""}`}
      />
      {drawing && (
        <p className="pointer-events-none absolute top-2 left-2 rounded bg-sky-700/90 px-2 py-1 text-xs text-white">
          Drag on the image to mark the missed defect
        </p>
      )}
      {failed && (
        <p className="absolute inset-0 grid place-items-center text-sm text-slate-300">
          Could not load the image from storage.
        </p>
      )}
      <div className="absolute top-2 right-2 flex gap-1">
        <ViewerButton title="Zoom in" onClick={() => viewerRef.current?.viewport.zoomBy(1.5)}>
          +
        </ViewerButton>
        <ViewerButton title="Zoom out" onClick={() => viewerRef.current?.viewport.zoomBy(1 / 1.5)}>
          −
        </ViewerButton>
        <ViewerButton title="Fit image" onClick={() => viewerRef.current?.viewport.goHome()}>
          ⤢
        </ViewerButton>
      </div>
    </div>
  );
}

function ViewerButton(props: { title: string; onClick: () => void; children: string }) {
  return (
    <button
      type="button"
      title={props.title}
      aria-label={props.title}
      onClick={props.onClick}
      className="grid size-8 place-items-center rounded bg-slate-800/80 text-lg text-white hover:bg-slate-700"
    >
      {props.children}
    </button>
  );
}
