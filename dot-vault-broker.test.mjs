import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {test} from "node:test";
import {broker} from "./tools/dot-vault-broker.mjs";

const pin = {owner:"Example", repo:"Example/lts-research-vault", id:42};

const hash = bytes => createHash("sha256").update(bytes).digest("hex");
const snapshot = {commit:"a".repeat(40),tree:"b".repeat(40),complete:true,files:{}};
const root = "problems/unclassified/alpha/";
const files = {[root+"problem.json"]:JSON.stringify({id:"alpha",source:"LTS"}), [root+"research/undated-id.md"]:"data"};
const approved = hash(JSON.stringify([pin.repo,pin.id,snapshot.commit,snapshot.tree,Object.entries(files)]));
function connector() {
  return {
    async getRepo() {return {repository_full_name:pin.repo,id:pin.id,owner:{login:pin.owner},
      visibility:"private",archived:false,default_branch:"main",permissions:{pull:true,push:true}};},
    async fetchFile(repo,ref,path) {
      assert.equal(repo,pin.repo);
      return {encoding:"base64",content:Buffer.from(path===".vault-format"?"problem-v1\n":files[path]).toString("base64")};
    },
    async tree(repo,tree,entries) {
      assert.equal(tree,snapshot.tree);
      assert.equal(entries.length,2);
      return {sha:"c".repeat(40)};
    },
    async commit(repo,parent) {assert.equal(parent,snapshot.commit);return {sha:"d".repeat(40)};},
    async branch(repo,name,sha) {assert.match(name,/^vault\/dot-/);this.tip=sha;},
    async pull(repo,head) {return {base:"main",head,number:1,head_sha:this.tip};}
  };
}
test("pinned dossier changes create a private proposal only", async () => {
  const api = connector(), client = broker(api,pin);
  assert.equal((await client.propose(snapshot,{files},approved)).status,"proposed");
  await assert.rejects(client.propose(snapshot,{files},"bad"));
  assert.equal((await client.propose({...snapshot,files},{files},approved)).status,"unchanged");
  const parent = "problems/unclassified/collection/";
  const nested = parent+"members/alpha/";
  const member = Object.fromEntries(Object.entries(files).map(([p,v])=>[p.replace(root,nested),v]));
  const approval = hash(JSON.stringify([pin.repo,pin.id,snapshot.commit,snapshot.tree,Object.entries(member)]));
  const inventory = {...member,[parent+"dossier.json"]:"descriptor"};
  await assert.rejects(client.propose(snapshot,{files:member},approval));
  await assert.rejects(client.propose({...snapshot,files:inventory},{files},approved));
  const nestedApi = connector();
  nestedApi.fetchFile = (repo,ref,path)=>api.fetchFile(repo,ref,path.replace(nested,root));
  assert.equal((await broker(nestedApi,pin).propose({...snapshot,files:inventory},
    {files:member},approval)).status,"unchanged");
  await assert.rejects(client.propose({...snapshot,files:{"problems/cs/alpha/problem.json":"abc"}},{files},approved));
  const read = api.fetchFile;
  api.fetchFile = async (...args) => args[2]===root+"problem.json" ?
    {encoding:"base64",content:Buffer.from(JSON.stringify({id:"alpha",source:"LTS",title:"Alpha"})).toString("base64")} :
    read(...args);
  assert.equal((await client.propose({...snapshot,files},{files},approved)).status,"unchanged");
  api.getRepo = async ()=>({visibility:"public"});
  await assert.rejects(client.propose(snapshot,{files},approved));
});
test("wrong private bytes block a branch and ambiguous writes are not replayed",async()=>{
  const api=connector();
  api.fetchFile = async ()=>({encoding:"base64",content:"AA=="});
  await assert.rejects(broker(api,pin).propose(snapshot,{files},approved));
  assert.equal(api.tip,undefined);
  const lost=connector();
  let attempts=0;
  lost.branch=async()=>{attempts++;throw Error("lost response");};
  await assert.rejects(broker(lost,pin).propose(snapshot,{files},approved));
  assert.equal(attempts,1);
});
