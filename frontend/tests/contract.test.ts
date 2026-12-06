import { readFileSync, readdirSync } from "node:fs";
import { basename, join } from "node:path";
import { fileURLToPath } from "node:url";

import Ajv2020 from "ajv/dist/2020";
import { describe, expect, it } from "vitest";

const repoRoot = fileURLToPath(new URL("../../", import.meta.url));
const schemaDir = join(repoRoot, "contracts", "v1");
const fixtureDir = join(repoRoot, "contracts", "fixtures");

function loadJson(path: string): Record<string, unknown> {
  return JSON.parse(readFileSync(path, "utf-8")) as Record<string, unknown>;
}

const schemaFiles = readdirSync(schemaDir).filter((file) => file.endsWith(".json"));

const ajv = new Ajv2020({ allErrors: true, strict: false });
const schemas = schemaFiles.map((file) => loadJson(join(schemaDir, file)));
for (const schema of schemas) {
  ajv.addSchema(schema);
}

function fixtureName(schemaFile: string): string {
  return schemaFile.replace(".v1", "");
}

describe("shared wire contracts", () => {
  it("loads every schema", () => {
    expect(schemaFiles.length).toBeGreaterThan(0);
    for (const schema of schemas) {
      expect(schema.$id).toBeTruthy();
    }
  });

  for (const schema of schemas) {
    const id = schema.$id as string;
    const name = fixtureName(basename(id));

    it(`accepts a valid fixture for ${name}`, () => {
      const validate = ajv.getSchema(id);
      expect(validate).toBeTruthy();
      const payload = loadJson(join(fixtureDir, "valid", name));
      expect(validate?.(payload), JSON.stringify(validate?.errors)).toBe(true);
    });

    it(`rejects an invalid fixture for ${name}`, () => {
      const validate = ajv.getSchema(id);
      expect(validate).toBeTruthy();
      const payload = loadJson(join(fixtureDir, "invalid", name));
      expect(validate?.(payload)).toBe(false);
    });
  }
});
