// A Dot host injects its existing authenticated GitHub connector. This module
// does not discover credentials, launch a CLI, or start a background uploader.
import {createHash} from "node:crypto";
import {Buffer} from "node:buffer";


const sha = /^[a-f0-9]{40}$/u;
const digest = data => createHash("sha256").update(data).digest("hex");
const block = message => {throw new Error(message);};

// The coordinator supplies an independently pinned main commit, tree and complete
// regular-file inventory. This adapter can only propose a reviewed create-only delta.
export function broker(tools, trusted) {
  const {repo,owner,id} = trusted;
  if (!/^[a-zA-Z0-9-]+$/u.test(owner) || repo !== owner+"/lts-research-vault" ||
      !Number.isSafeInteger(id) || id<=0) block("Invalid pinned Vault");
  async function verify(write) {
    const r = await tools.getRepo(repo);
    if (r.repository_full_name!==repo || r.owner?.login!==owner || Number(r.id)!==id ||
        r.visibility!=="private" || r.default_branch!=="main" || r.archived!==false ||
        !r.permissions?.pull || (write && !r.permissions.push)) block("Wrong private Vault or permissions");
  }
  async function read(ref,path) {
    const file = await tools.fetchFile(repo,ref,path);
    if (file.encoding!=="base64" || typeof file.content!=="string" || file.content.length>1024*1024)
      block("Incomplete file");
    return Buffer.from(file.content,"base64");
  }
  return Object.freeze({
    async read(ref,path,hash) {
      if (!sha.test(ref) || !/^problems\/[\w./-]+$/u.test(path) || path.includes("..")) block("Invalid source");
      await verify(false);
      const data = await read(ref,path);
      if (digest(data)!==hash) block("Changed evidence");
      return data;
    },
    async propose(snapshot,plan,approvedDigest) {
      const files = Object.entries(plan.files).sort(([a],[b])=>a<b?-1:a>b?1:0);
      const key = digest(JSON.stringify([repo,id,snapshot.commit,snapshot.tree,files]));
      if (key!==approvedDigest || !sha.test(snapshot.commit) || !sha.test(snapshot.tree) ||
          !snapshot.complete || files.length<2 || files.length>64) block("Unapproved or incomplete proposal");
      const parts = files[0][0].split("/");
      const nested = parts[3]==="members";
      const prefix = parts.slice(0,nested ? 5 : 3).join("/")+"/";
      const entries = [];
      if (!/^problems\/[\w-]+\/[\w.-]+\/(?:members\/[\w.-]+\/)?$/u.test(prefix) ||
          prefix.includes("..") || prefix.includes("/./")) block("Invalid problem");
      const parent = parts.slice(0,3).join("/")+"/dossier.json";
      if (nested ? !Object.hasOwn(snapshot.files,parent) || !Object.hasOwn(snapshot.files,prefix+"problem.json")
                 : Object.hasOwn(snapshot.files,parent)) block("Use a pinned technical ID");
      const slug = prefix.split("/").at(-2);
      if (Object.keys(snapshot.files).some(path => path.startsWith("problems/") &&
          path.endsWith("/"+slug+"/problem.json") && path!==prefix+"problem.json"))
        block("Project against the pinned dossier folder");
      await verify(true);
      if (!(await read(snapshot.commit,".vault-format")).equals(Buffer.from("problem-v1\n")))
        block("Wrong format");
      for (const [path,text] of files) {
        const leaf = path.slice(prefix.length);
        if (!path.startsWith(prefix) || typeof text!=="string" || Buffer.byteLength(text)>524288 ||
            !/^(problem\.json|research\/[\w-]+\.md|artifacts\/[0-9a-f]{64}\/[\w.-]+)$/u.test(leaf) ||
            leaf.includes("..")) block("Unexpected proposal file");
        if (leaf.startsWith("artifacts/") && digest(text)!==leaf.split("/")[1]) block("Changed artifact");
        if (Object.hasOwn(snapshot.files,path)) {
          const saved = await read(snapshot.commit,path);
          if (saved.equals(Buffer.from(text))) continue;
          if (leaf!=="problem.json") block("Immutable conflict");
          // An existing descriptor owns the title and subject. Never replace it.
          const before = JSON.parse(saved.toString()), identity = JSON.parse(text);
          if (!before.id || before.id!==identity.id || before.source!=="LTS" || identity.source!=="LTS")
            block("Different problem identity");
        } else entries.push({path,mode:"100644",type:"blob",content:text});
      }
      if (!files.some(([path])=>path.startsWith(prefix+"research/")) ||
          !files.some(([path])=>path===prefix+"problem.json")) block("Incomplete dossier");
      if (!entries.length) return {status:"unchanged",commit:snapshot.commit};
      const branch = "vault/dot-"+key.slice(0,24);
      const tree = await tools.tree(repo,snapshot.tree,entries);
      const commit = await tools.commit(repo,snapshot.commit,tree.sha);
      if (!sha.test(commit.sha)) block("Unknown proposed commit");
      for (const entry of entries)
        if (!(await read(commit.sha,entry.path)).equals(Buffer.from(entry.content))) block("Changed readback");
      await tools.branch(repo,branch,commit.sha);
      const pr = await tools.pull(repo,branch);
      if (pr.head_sha!==commit.sha || pr.base!=="main" || pr.head!==branch) block("Reconcile private proposal");
      return {status:"proposed",branch,commit:commit.sha,pr:pr.number};
    }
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
    tree: (repo,base_tree_sha,tree_elements) => get(tools.mcp__codex_apps__github_create_tree(
      {repository_full_name:repo,base_tree_sha,tree_elements})),
    commit: (repo,parent_sha,tree_sha) => get(tools.mcp__codex_apps__github_create_commit(
      {repository_full_name:repo,parent_sha,tree_sha,message:"docs(vault): add selected problem evidence"})),
    branch: (repo,branch_name,sha) => get(tools.mcp__codex_apps__github_create_branch(
      {repository_full_name:repo,branch_name,sha})),
    pull: (repo,head) => get(tools.mcp__codex_apps__github_create_pull_request(
      {repository_full_name:repo,base:"main",head,title:"docs(vault): review selected problem evidence"}))
  };
}
