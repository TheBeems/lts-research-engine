import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {test} from "node:test";
import {broker} from "./tools/dot-vault-broker.mjs";

const pin = {owner:"Example", repo:"Example/lts-research-vault", id:42};
const branch = "research-vault";
const bytes = Buffer.from(JSON.stringify({version:1, vault:{repo:pin.repo, id:pin.id, branch}}));
const key = createHash("sha256").update(bytes).digest("hex");
const commit = "a".repeat(40);
function fake() {
  const writes = [], reads = [];
  let saved;
  return {
    writes, reads,
    metadata:{owner:{login:pin.owner}, repository_full_name:pin.repo, id:pin.id, visibility:"private", default_branch:"main",
              archived:false, permissions:{pull:true,push:true}},
    async getRepo(repo) {assert.equal(repo,pin.repo);return this.metadata;},
    async createFile(repo, ref, path, text) {
      assert.equal(repo,pin.repo);
      assert.equal(ref,branch);
      writes.push(path);
      if (saved) throw Error("already exists");
      saved = Buffer.from(text);
      return {commit_sha:commit};
    },
    async fetchFile(repo, ref, path) {
      assert.equal(repo,pin.repo);
      assert.equal(path,writes[0]);
      reads.push(ref);
      return {encoding:"base64", content:saved.toString("base64")};
    },
  };
}
test("save one file, reread exact commit and branch, then recover without credentials", async () => {
  const api=fake(), adapter=broker(api,pin);
  const receipt=await adapter.save(key,bytes,true);
  assert.equal(receipt.status,"verified");
  assert.deepEqual(api.writes,[`dot-checkpoints/v1/${key}.json`]);
  assert.deepEqual(api.reads,[commit,branch]);
  assert.deepEqual(await adapter.read(key),bytes);
  assert.equal((await adapter.save(key,bytes,true)).status,"already-present");
});
test("deny other or public Vaults, corrupt bytes, or absent approval without writing", async () => {
  const api=fake(), adapter=broker(api,pin);
  await assert.rejects(adapter.save(key,bytes,false),/not approved/);
  await assert.rejects(adapter.save(key,Buffer.from("oops"),true),/digest/);
  api.metadata.visibility="public";
  await assert.rejects(adapter.save(key,bytes,true),/visibility/);
  assert.deepEqual(api.writes,[]);
});
test("do not retry a commit when readback fails", async () => {
  const api=fake(), adapter=broker(api,pin);
  api.fetchFile=async () => ({encoding:"base64",content:"YQ=="});
  await assert.rejects(adapter.save(key,bytes,true),/digest/);
  assert.equal(api.writes.length,1);
});
