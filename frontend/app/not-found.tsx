import Link from "next/link";
import { Button } from "@/components/ui/button";

export default function NotFound() {
  return (
    <div className="py-16">
      <h1 className="text-2xl font-semibold">This page does not exist</h1>
      <Button asChild className="mt-6">
        <Link href="/">Test a PDF</Link>
      </Button>
    </div>
  );
}
