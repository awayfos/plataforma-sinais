import { mkdirSync, rmSync } from "node:fs";
import { DIR } from "./ajuda";

export default function globalSetup(): void {
  rmSync(DIR, { recursive: true, force: true });
  mkdirSync(DIR, { recursive: true });
}
