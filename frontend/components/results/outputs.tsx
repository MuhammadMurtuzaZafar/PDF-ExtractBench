"use client";

import { useEffect, useState } from "react";
import Markdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { PdfViewer } from "@/components/pdf-viewer";
import { Metrics } from "@/components/results/metrics";
import { Button } from "@/components/ui/button";
import { Select } from "@/components/ui/field";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { api } from "@/lib/api";
import { bytes, capitalize } from "@/lib/format";
import type { Artifact, Run } from "@/lib/types";
import { cn } from "@/lib/utils";

const ORIGINAL = "original";
const PREVIEW_CHARS = 200_000;
const TABS: { id: Artifact["kind"]; label: string }[] = [
  { id: "text", label: "Extracted text" },
  { id: "markdown", label: "Markdown" },
  { id: "json", label: "JSON" },
  { id: "tables", label: "Tables" },
  { id: "images", label: "Images" },
];

async function load(url: string): Promise<string> {
  const response = await fetch(url);
  if (!response.ok) throw new Error();
  return response.text();
}

function FilePreview({ url, artifact }: { url: string; artifact: Artifact }) {
  const [content, setContent] = useState<string | null>();
  const [raw, setRaw] = useState(false);

  useEffect(() => {
    let current = true;
    setContent(undefined);
    load(url).then(
      (text) => current && setContent(text),
      () => current && setContent(null),
    );
    return () => {
      current = false;
    };
  }, [url]);

  if (content === undefined) return <p className="p-4 text-sm text-muted-foreground">Loading output</p>;
  if (content === null) return <p className="p-4 text-sm text-destructive">This output could not be loaded.</p>;
  if (!content.trim()) return <p className="p-4 text-sm text-muted-foreground">The model found nothing to extract.</p>;

  const shown = content.slice(0, PREVIEW_CHARS);
  const rendered = artifact.format === "md" && !raw;
  return (
    <div className="p-4">
      {artifact.format === "md" && (
        <label className="mb-3 flex w-fit cursor-pointer items-center gap-2 text-sm">
          <input type="checkbox" className="size-4 accent-primary" checked={raw} onChange={() => setRaw(!raw)} />
          Show Markdown source
        </label>
      )}
      {rendered ? (
        <div className="prose-output text-[15px]">
          {/* Raw HTML is not rendered, and images are dropped because their addresses come from the PDF. */}
          <Markdown remarkPlugins={[remarkGfm]} disallowedElements={["img"]}>
            {shown.replace(/<!--[\s\S]*?-->/g, "")}
          </Markdown>
        </div>
      ) : (
        <pre className={cn("text-sm break-words whitespace-pre-wrap", artifact.format === "txt" && "font-sans leading-relaxed")}>
          {shown}
        </pre>
      )}
      {content.length > PREVIEW_CHARS && (
        <p className="mt-4 text-sm text-muted-foreground">Only the start is shown. Download the file to see all of it.</p>
      )}
    </div>
  );
}

function Images({ run, model, artifacts }: { run: Run; model: string; artifacts: Artifact[] }) {
  return (
    <ul className="grid gap-4 p-4">
      {artifacts.map((artifact) => (
        <li key={artifact.name}>
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img
            src={api.artifactUrl(run.id, model, artifact)}
            alt={`${artifact.label ? capitalize(artifact.label) : "Image"} from page ${artifact.page}`}
            loading="lazy"
            className="max-w-full border bg-white"
          />
          <a
            href={api.artifactUrl(run.id, model, artifact)}
            className="mt-1 inline-block py-1 text-sm text-primary underline underline-offset-4"
          >
            {artifact.name.split("/").pop()} ({bytes(artifact.size)})
          </a>
          {artifact.label && <p className="text-sm">Recognised as: {artifact.label}</p>}
          {artifact.description && (
            <div className="text-sm">
              <p className="break-words">{artifact.description}</p>
              <p className="text-muted-foreground">Description written by AI. It may be wrong.</p>
            </div>
          )}
          {artifact.text && (
            <details className="text-sm" open>
              <summary className="cursor-pointer py-1 font-medium">Text in this image</summary>
              <p className="break-words whitespace-pre-line text-muted-foreground">{artifact.text}</p>
            </details>
          )}
        </li>
      ))}
    </ul>
  );
}

function ModelOutput({ run, model, kind }: { run: Run; model: string; kind: Artifact["kind"] }) {
  const result = run.results.find((r) => r.model_id === model);
  const artifacts = result?.artifacts?.filter((a) => a.kind === kind) ?? [];
  if (!result) return null;
  const downloads = kind === "images" ? [] : artifacts;
  const preview = artifacts.find((a) => a.format === "md") ?? artifacts[0];
  return (
    <>
      {result.error && <p className="border-b bg-destructive-soft px-4 py-3 text-sm">{result.error}</p>}
      {result.warnings?.map((warning) => (
        <p key={warning} className="border-b bg-warning-soft px-4 py-3 text-sm">
          {warning}
        </p>
      ))}
      {downloads.length > 0 && (
        <p className="flex flex-wrap gap-x-4 border-b px-4 py-1 text-sm">
          {downloads.map((a) => (
            <a
              key={a.name}
              href={api.artifactUrl(run.id, model, a)}
              className="flex min-h-9 items-center text-primary underline underline-offset-4"
            >
              {a.name} ({bytes(a.size)})
            </a>
          ))}
        </p>
      )}
      {kind === "images" && artifacts.length ? (
        <Images run={run} model={model} artifacts={artifacts} />
      ) : kind === "tables" && result.table_count === 0 ? (
        <p className="p-4 text-sm text-muted-foreground">The model found no tables.</p>
      ) : preview ? (
        <FilePreview url={api.artifactUrl(run.id, model, preview)} artifact={preview} />
      ) : (
        <p className="p-4 text-sm text-muted-foreground">
          {result.status === "completed" ? "There is no output of this kind." : "This model produced no output."}
        </p>
      )}
    </>
  );
}

export function Outputs({ run }: { run: Run }) {
  const kinds = TABS.filter(({ id }) => run.results.some((r) => r.artifacts?.some((a) => a.kind === id)));
  const finished = run.results.filter((r) => r.artifacts?.length);
  const [tab, setTab] = useState<string>(kinds[0]?.id ?? "metrics");
  const [panes, setPanes] = useState<string[]>([ORIGINAL, (finished[0] ?? run.results[0]).model_id]);
  const choices = [
    ...(run.document.files_deleted ? [] : [{ id: ORIGINAL, name: "Original PDF" }]),
    ...run.results.map((r) => ({ id: r.model_id, name: r.model_name })),
  ];
  const visible = panes.map((pane) => (choices.some((c) => c.id === pane) ? pane : choices[0].id));
  const unused = choices.find((c) => !visible.includes(c.id));

  return (
    <Tabs value={tab} onValueChange={setTab}>
      <div className="flex flex-wrap items-end justify-between gap-x-4">
        <TabsList aria-label="Results" className="min-w-0 flex-1">
          {kinds.map(({ id, label }) => (
            <TabsTrigger key={id} value={id}>
              {label}
            </TabsTrigger>
          ))}
          <TabsTrigger value="metrics">Benchmark metrics</TabsTrigger>
        </TabsList>
        {tab !== "metrics" && visible.length < 3 && unused && (
          <Button variant="outline" size="sm" className="my-2" onClick={() => setPanes([...visible, unused.id])}>
            Add a column
          </Button>
        )}
      </div>

      {tab === "metrics" ? (
        <Metrics run={run} />
      ) : (
        <div className={cn("mt-4 grid gap-4", visible.length === 3 ? "lg:grid-cols-3" : visible.length === 2 && "md:grid-cols-2")}>
          {visible.map((pane, index) => (
            <section
              key={index}
              aria-label={choices.find((c) => c.id === pane)?.name}
              className="min-w-0 overflow-hidden rounded-xl border bg-card"
            >
              <div className="flex items-center justify-between gap-2 border-b p-2">
                <Select
                  aria-label={`Column ${index + 1} shows`}
                  className="min-w-0 border-transparent font-semibold"
                  value={pane}
                  onChange={(event) => setPanes(visible.with(index, event.target.value))}
                >
                  {choices.map(({ id, name }) => (
                    <option key={id} value={id}>
                      {name}
                    </option>
                  ))}
                </Select>
                {visible.length > 1 && (
                  <Button variant="ghost" size="sm" onClick={() => setPanes(visible.filter((_, i) => i !== index))}>
                    Close
                  </Button>
                )}
              </div>
              <div className="max-h-[75vh] overflow-y-auto">
                {pane === ORIGINAL ? (
                  <PdfViewer url={api.documentUrl(run.document.id)} pages={run.pages} />
                ) : (
                  <ModelOutput run={run} model={pane} kind={tab as Artifact["kind"]} />
                )}
              </div>
            </section>
          ))}
        </div>
      )}
    </Tabs>
  );
}
