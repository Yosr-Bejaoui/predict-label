/// <reference types="node" />
import * as fs from 'node:fs';
import * as path from 'node:path';

const candidateDirs = [
  path.resolve(process.cwd(), 'frontend/src/i18n'),
  path.resolve(process.cwd(), 'src/i18n'),
];
const localDir = candidateDirs.find((dir) => fs.existsSync(dir)) ?? candidateDirs[0];
const files = ['en.json', 'fr.json', 'ar.json'];

function flattenKeys(obj: Record<string, unknown>, prefix = ''): string[] {
  return Object.keys(obj).reduce((acc: string[], key) => {
    const value = obj[key];
    const newPrefix = prefix ? `${prefix}.${key}` : key;
    if (typeof value === 'object' && value !== null && !Array.isArray(value)) {
      acc.push(...flattenKeys(value as Record<string, unknown>, newPrefix));
    } else {
      acc.push(newPrefix);
    }
    return acc;
  }, []);
}

const keySets = Object.fromEntries(
  files.map((file) => {
    const filePath = path.join(localDir, file);
    const content = fs.readFileSync(filePath, 'utf-8');
    const json = JSON.parse(content) as Record<string, unknown>;
    const keys = flattenKeys(json);
    return [file, new Set(keys)];
  }),
);

const base = keySets[files[0]];
for (const file of files.slice(1)) {
  const missingKeys = Array.from(base).filter((key) => !keySets[file].has(key));
  const extraKeys = Array.from(keySets[file]).filter((key) => !base.has(key));
  if (missingKeys.length > 0 || extraKeys.length > 0) {
    console.error(`Discrepancies found in ${file}:`);
    if (missingKeys.length > 0) {
      console.error(`  Missing keys: ${missingKeys.join(', ')}`);
    }
    if (extraKeys.length > 0) {
      console.error(`  Extra keys: ${extraKeys.join(', ')}`);
    }
    process.exit(1);
  }else{
    console.log(`No discrepancies found in ${file}.`);
  }
}
