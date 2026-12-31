"use client";

import { PdfViewer } from "@/components/pdf-viewer";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { api } from "@/lib/api";
import { bytes, plural } from "@/lib/format";
import type { PdfDocument } from "@/lib/types";

const KINDS = {
  digital: "Digital, with stored text",
  scanned: "Scanned pages",
  mixed: "Digital and scanned pages",
};
const SHOWN = ["Title", "Author", "Creator"];

export function FileCard({ document, onRemove }: { document: PdfDocument; onRemove: () => void }) {
  const { info } = document;
  const details: [string, string][] = [
    ["Size", bytes(document.size_bytes)],
    ["Pages", String(document.page_count)],
    ["Kind", KINDS[document.category]],
  ];
  for (const key of SHOWN) if (info.metadata?.[key]) details.push([key, info.metadata[key]]);
  if (info.pdf_version) details.push(["PDF version", info.pdf_version]);
  if (info.has_scripts) details.push(["Scripts", "Contains scripts. They are never run."]);

  return (
    <Card aria-label="Your PDF" className="overflow-hidden">
      <div className="flex items-start justify-between gap-3 p-4">
        <div className="min-w-0">
          <h2 className="font-semibold break-words">{document.filename}</h2>
          <p className="text-sm text-muted-foreground">
            {plural(document.page_count, "page")}, {bytes(document.size_bytes)}
          </p>
        </div>
        <Button variant="outline" size="sm" onClick={onRemove}>
          Remove
        </Button>
      </div>
      <div className="grid border-t md:grid-cols-[minmax(0,24rem)_1fr]">
      <div className="max-h-[22rem] overflow-y-auto border-b bg-muted md:border-r md:border-b-0">
        <PdfViewer
          url={api.documentUrl(document.id)}
          pages={Array.from({ length: document.page_count }, (_, i) => i + 1)}
        />
      </div>
      <dl className="grid grid-cols-[auto_1fr] gap-x-4 content-start gap-y-1.5 p-4 text-sm">
        {details.map(([name, value]) => (
          <div key={name} className="contents">
            <dt className="text-muted-foreground">{name}</dt>
            <dd className="min-w-0 break-words">{value}</dd>
          </div>
        ))}
      </dl>
      </div>
    </Card>
  );
}
