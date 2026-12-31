"use client";

import { ChevronLeft, ChevronRight } from "lucide-react";
import type { PDFDocumentProxy, RenderTask } from "pdfjs-dist";
import { useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/button";

async function open(source: { url: string }) {
  const pdfjs = await import("pdfjs-dist");
  pdfjs.GlobalWorkerOptions.workerSrc = "/pdfjs/pdf.worker.min.mjs";
  return pdfjs.getDocument({
    ...source,
    cMapUrl: "/pdfjs/cmaps/",
    standardFontDataUrl: "/pdfjs/standard_fonts/",
    wasmUrl: "/pdfjs/wasm/",
    iccUrl: "/pdfjs/iccs/",
  });
}

/** Shows one page at a time. `pages` limits which pages can be reached. */
export function PdfViewer({ url, pages }: { url: string; pages: number[] }) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const [pdf, setPdf] = useState<PDFDocumentProxy>();
  const [index, setIndex] = useState(0);
  const [failed, setFailed] = useState(false);
  const number = pages[Math.min(index, pages.length - 1)];

  useEffect(() => {
    let task: Awaited<ReturnType<typeof open>> | undefined;
    let current = true;
    setFailed(false);
    open({ url })
      .then((opened) => {
        task = opened;
        if (!current) return task.destroy();
        return task.promise.then((document) => current && setPdf(document));
      })
      .catch(() => current && setFailed(true));
    return () => {
      current = false;
      setPdf(undefined);
      task?.destroy();
    };
  }, [url]);

  useEffect(() => {
    if (!pdf) return;
    let render: RenderTask | undefined;
    let current = true;
    pdf
      .getPage(number)
      .then((page) => {
        const target = canvas.current;
        if (!current || !target) return;
        const natural = page.getViewport({ scale: 1 });
        const width = Math.min((target.parentElement?.clientWidth ?? 600) * devicePixelRatio, 2000);
        const viewport = page.getViewport({ scale: width / natural.width });
        target.width = viewport.width;
        target.height = viewport.height;
        render = page.render({ canvas: target, viewport });
        return render.promise;
      })
      .catch((error: Error) => {
        if (current && error.name !== "RenderingCancelledException") setFailed(true);
      });
    return () => {
      current = false;
      render?.cancel();
    };
  }, [pdf, number]);

  if (failed) return <p className="p-4 text-sm text-muted-foreground">The preview could not be shown.</p>;
  return (
    <div>
      <div className="bg-white">
        <canvas ref={canvas} role="img" aria-label={`Page ${number} of the original PDF`} className="block w-full" />
      </div>
      {pages.length > 1 && (
        <div className="flex items-center justify-center gap-2 border-t py-1 text-sm tabular-nums">
          <Button variant="ghost" size="icon" aria-label="Previous page" disabled={index === 0} onClick={() => setIndex(index - 1)}>
            <ChevronLeft />
          </Button>
          Page {number}
          <Button
            variant="ghost"
            size="icon"
            aria-label="Next page"
            disabled={index >= pages.length - 1}
            onClick={() => setIndex(index + 1)}
          >
            <ChevronRight />
          </Button>
        </div>
      )}
    </div>
  );
}
