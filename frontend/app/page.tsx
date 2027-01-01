import { Playground } from "@/components/playground/playground";

export default function HomePage() {
  return (
    <>
      <h1 className="text-3xl font-semibold tracking-tight sm:text-4xl">Test PDF extraction models on your own file</h1>
      <p className="mt-3 max-w-2xl text-muted-foreground">
        Upload a PDF, choose what to extract, and compare the output, speed and memory use of several models.
      </p>
      <Playground />
    </>
  );
}
