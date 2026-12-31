// Fetches the apps listed in the built-in catalog, each at its pinned commit.
// Only public/apps.json is read here: sources added in the browser can never run this.
import { execFileSync } from "node:child_process";
import { existsSync, readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const root = dirname(fileURLToPath(import.meta.url));
const { apps } = JSON.parse(readFileSync(join(root, "public/apps.json"), "utf8"));
const git = (...args) => execFileSync("git", args, { stdio: "inherit" });

for (const app of apps.filter((entry) => entry.install)) {
  const target = join(root, "apps", app.id);
  if (!existsSync(target)) git("clone", app.install.repo, target);
  git("-C", target, "checkout", "--quiet", app.install.commit);
  console.log(`${app.name}: ready at ${app.install.commit}`);
}
