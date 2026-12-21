// A Dot host injects its existing authenticated GitHub connector. This module
// does not discover credentials, launch a CLI, or start a background uploader.
import {createHash} from "node:crypto";
import {Buffer} from "node:buffer";

const branch = "research-vault";
const digest = raw => createHash("sha256").update(raw).digest("hex");
const sha = /^[a-f0-9]{40}$/u;
const keyPattern = /^[a-f0-9]{64}$/u;
const limit = 70 * 1024;
const block = message => {throw new Error(message);};
function path(key) {
  if (!keyPattern.test(key)) block("Invalid checkpoint identifier");
  return `dot-checkpoints/v1/${key}.json`;
}

export function broker(tools, trusted) {
  // The project packet cannot supply the effective account or repository.
  const {repo, owner, id} = Object.freeze({...trusted});
  if (!/^[a-zA-Z0-9-]+$/u.test(owner) || repo !== `${owner}/lts-research-vault`
      || !Number.isSafeInteger(id) || id <= 0) block("Invalid pinned Vault");
  const requireRepo = async writes => {
    const r = await tools.getRepo(repo);
    if (r.repository_full_name !== repo || r.owner?.login !== owner || Number(r.id) !== id
        || r.visibility !== "private" || r.default_branch !== "main" || r.archived !== false
        || r.permissions?.pull !== true || (writes && r.permissions?.push !== true))
      block("Vault identity, visibility or access changed");
  };
  const packet = (bytes, key) => {
    if (!Buffer.isBuffer(bytes) || bytes.length === 0 || bytes.length > limit || digest(bytes) !== key)
      block("Checkpoint bytes or digest mismatch");
    const row = JSON.parse(new TextDecoder("utf-8", {fatal:true}).decode(bytes));
    if (row.version !== 1 || row.vault?.repo !== repo || row.vault?.id !== id
        || row.vault?.branch !== branch) block("Checkpoint belongs to another Vault");
    return bytes;
  };
  const readAt = async (file, ref, key) => {
    const r = await tools.fetchFile(repo, ref, file);
    if (r.encoding !== "base64" || typeof r.content !== "string" || r.content.length > limit * 2)
      block("Vault response is not a complete checkpoint");
    return packet(Buffer.from(r.content, "base64"), key);
  };
  return Object.freeze({
    async read(key) {
      const file = path(key);
      await requireRepo(false);
      return readAt(file, branch, key);
    },
    async save(key, bytes, approved) {
      // The trusted host sets this after validating the approved exact packet.
      if (approved !== true) block("Selected checkpoint is not approved by the coordinator");
      const file = path(key);
      const payload = Buffer.from(packet(bytes, key));
      await requireRepo(true);
      let ref;
      try {
        const r = await tools.createFile(repo, branch, file, payload.toString("utf-8"),
                                         "docs(vault): record selected Dot checkpoint");
        if (!sha.test(r.commit_sha)) block("Unknown Vault commit");
        ref = r.commit_sha;
      } catch {
        // A collision or lost response is reconciled with one read, not retry.
        await requireRepo(false);
        await readAt(file, branch, key);
        return {status:"already-present", path:file, sha256:key};
      }
      await requireRepo(false);
      await readAt(file, ref, key);
      await readAt(file, branch, key);
      return {status:"verified", path:file, sha256:key, commit:ref};
    },
  });
}

// This is the only required integration surface in an authenticated Dot host.
export function githubConnector(tools) {
  const get = async response => {
    const r = await response;
    if (r?.isError || !r?.structuredContent || r.structuredContent.error)
      block("GitHub connector did not return a verified response");
    return r.structuredContent;
  };
  return {
    getRepo: repo => get(tools.mcp__codex_apps__github_get_repo({repository_full_name:repo})),
    fetchFile: (repo, ref, path) => get(tools.mcp__codex_apps__github_fetch_file(
      {repository_full_name:repo, ref, path, encoding:"base64"})),
    createFile: (repo, branch, path, content, message) => get(tools.mcp__codex_apps__github_create_file(
      {repository_full_name:repo, branch, path, content, message})),
  };
}
