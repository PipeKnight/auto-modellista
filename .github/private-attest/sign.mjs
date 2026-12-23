// Personal private repositories cannot store attestations in GitHub's API.
// Sign with the private GitHub Sigstore instance and keep the bundle with the build.
import { attestProvenance } from '@actions/attest';
import { readFileSync, writeFileSync } from 'node:fs';

const subjects = readFileSync('release/SHA256SUMS', 'utf8').trimEnd().split('\n').map(line => {
    const match = /^([a-f0-9]{64})  (AutoModellista[-a-zA-Z0-9.]+)$/.exec(line);
    if (!match) throw new Error('Unexpected release checksum entry');
    return { name: match[2], digest: { sha256: match[1] } };
});
if (subjects.length !== 7) throw new Error('Expected seven checked desktop packages');
const result = await attestProvenance({
    subjects, token: process.env.GH_TOKEN, sigstore: 'github', skipWrite: true,
});
writeFileSync('release/provenance.jsonl', JSON.stringify(result.bundle) + '\n', { flag: 'wx' });
