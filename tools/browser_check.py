"""Optional real-browser integration tests. Run from the repository root."""
import argparse
from contextlib import contextmanager
import json
from statistics import median
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from playwright.sync_api import expect, sync_playwright


class Demo:
    def __init__(self, directory, browser, images=None):
        self.dir = directory
        self.browser = browser
        self.images = images
        self.cli = [sys.executable, "-B", "-m", "lts_research", "--config-dir", str(directory/"settings")]

    def command(self, *args):
        return json.loads(subprocess.check_output([*self.cli, *args]))

    @contextmanager
    def open(self, *args):
        proc = subprocess.Popen([*self.cli, "ui", *args], stdout=subprocess.PIPE, text=True)
        page = self.browser.new_page(viewport={"width":1440, "height":1000}, color_scheme="light")
        page.set_default_timeout(6000)
        errors = []
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        try:
            url = proc.stdout.readline().strip()
            assert url.startswith("http://127.0.0.1:")
            origin = url.split("/#")[0]
            page.on("request", lambda r: errors.append("Unexpected request")
                    if not r.url.startswith(origin+"/") else None)
            page.goto(url)
            yield page
            assert not errors, errors
        except Exception:
            self.shot(page, "failed")
            print(errors, file=sys.stderr)
            raise
        finally:
            page.close()
            proc.terminate()
            proc.wait(timeout=10)
            proc.stdout.close()

    def shot(self, page, name):
        if self.images:
            self.images.mkdir(exist_ok=True, parents=True)
            page.screenshot(path=self.images/(name+".png"),full_page=True, animations="disabled")

    def measure(self, kind, generate):
        ids = generate()
        assert len(ids)==100
        with self.open() as p:
            p.get_by_role("button", name=kind.title()+"s", exact=True).click()
            expect(p.locator("#pick")).to_be_visible()
            elapsed = []
            for i in range(-5, 100):
                duration = p.evaluate("""id => new Promise((resolve,reject) => {
                    const picker=document.getElementById('pick');
                    const begin=performance.now();
                    const timeout=setTimeout(()=>{observer.disconnect();reject(Error('Editor timed out'))},5000);
                    const observer=new MutationObserver(()=>{
                        if(document.getElementById('access')?.dataset.ready!==id) return;
                        observer.disconnect();
                        clearTimeout(timeout);
                        requestAnimationFrame(()=>requestAnimationFrame(()=>resolve(performance.now()-begin)));
                    });
                    observer.observe(document.getElementById('view'),{subtree:true,attributes:true,childList:true});
                    picker.value=id;
                    picker.dispatchEvent(new Event('change',{bubbles:true}));
                })""", ids[i])
                if i>=0:
                    elapsed.append(duration)
            print(json.dumps(dict(kind=kind, n=len(elapsed), median_ms=median(elapsed),
                                  p95_ms=sorted(elapsed)[94], max_ms=max(elapsed))))

    def save_revision(self, page, button, revision):
        with page.expect_response(lambda r: r.url.endswith("/api")
                                  and r.request.post_data_json["action"] == "save") as pending:
            button.click()
        response = pending.value
        assert response.ok, (response.status, response.json().get("error"))
        saved = response.json()
        assert saved["revision"] == revision, (saved["revision"], revision)
        expect(page.locator("#modal")).to_be_hidden()
        expect(page.locator("#badge")).to_have_text(f"Revision {revision}")
        expect(page.locator("#pick")).to_have_value(saved["id"])
        return saved["id"]

    def save_copy(self, page, name):
        # A committed revision must be visible even when the subsequent list refresh fails.
        def reject_refresh(route):
            if route.request.post_data_json["action"] == "boot":
                route.fulfill(status=503, json={"error":"List unavailable"})
            else:
                route.continue_()

        page.route("**/api", reject_refresh)
        try:
            page.locator("#name").fill(name)
            return self.save_revision(page, page.locator("dialog").get_by_role(
                "button", name="Save", exact=True), 1)
        except Exception:
            print("Save dialog error", page.locator("#modalError").text_content(), file=sys.stderr)
            raise
        finally:
            page.unroute("**/api", reject_refresh)

    def profiles(self):
        with self.open() as p:
            p.get_by_role("button", name="Profiles", exact=True).click()
            expect(p.locator("#access")).to_contain_text("3 of 3")
            self.shot(p, "profiles")
            p.get_by_role("switch", name="Allow network access").click()
            expect(p.locator("#access")).to_contain_text("Blocked")
            p.get_by_role("switch", name="LTS Wiki MCP").click()
            expect(p.locator("#access")).to_contain_text("2 of 2")
            p.get_by_text("Provider order", exact=True).click()
            p.get_by_label("Up Pinned snapshots for Search problems").click()
            p.get_by_text("Roles & skills", exact=True).click()
            p.get_by_role("switch",name="Finite certificates").click()
            p.get_by_text("Preferences", exact=True).click()
            p.get_by_label("Storage").select_option("vault")
            p.get_by_label("Learning").select_option("observe")
            p.get_by_role("button", name="Local Lean").click()
            p.get_by_role("switch",name="Request local Lean").click()
            expect(p.locator("#access")).to_contain_text("Blocked by policy")
            p.get_by_role("switch",name="Request local Lean").click()
            p.get_by_role("button",name="Save as",exact=True).click()
            key = self.save_copy(p, "Offline & exact <test>")
            personal = self.command("profile", "show", key)["settings"]
            assert personal["name"] == "Offline & exact <test>" and not personal["network"]
            assert personal["routes"]["problem.search"][0] == "snapshot"
            assert "template/finite-certificates" in personal["roles"]["researcher"]["skills"]
            assert not personal["localLean"]["enabled"] and personal["learning"] == "observe"
            self.command("run","select","--profile",key)
        with self.open() as p:
            p.get_by_role("button",name="Profiles",exact=True).click()
            expect(p.locator("#pick")).to_have_value(key)
            expect(p.locator("#access")).to_contain_text("2 of 2")
            p.get_by_role("button",name="Dark mode").click()
            p.set_viewport_size({"width":390, "height":844})
            self.shot(p, "profiles-dark")
            assert p.evaluate("document.documentElement.scrollWidth <= innerWidth")
            p.get_by_role("button",name="New profile").click()
            expect(p.locator("#access")).to_contain_text("0 of 0")
            pending=[]
            def delay(route):
                if route.request.post_data_json["action"]=="load":
                    pending.append(route)
                else:
                    route.continue_()
            p.route("**/api",delay)
            with p.expect_request("**/api"):
                p.locator("#pick").select_option("deep-research")
            expect(p.locator("#view")).to_have_attribute("inert","")
            assert pending
            switch = p.locator('[data-id="sqlite"]').bounding_box()
            p.mouse.click(switch["x"]+5,switch["y"]+5)
            assert not p.locator('[data-id="sqlite"]').is_checked()
            pending.pop().continue_()
            expect(p.locator("#access")).to_have_attribute("data-ready","deep-research")
            p.unroute("**/api",delay)
            for name in ("formalization", "quick-research", "deep-research"):
                p.locator("#pick").select_option(name)
                expect(p.locator("#access")).to_have_attribute("data-ready",name)
                expect(p.locator("#badge")).to_have_text("Template")
                expect(p.locator("#access")).to_contain_text("Off")
        return key

    def teams(self):
        with self.open() as p:
            expect(p.get_by_text("First ranked target")).to_be_visible()
            self.shot(p, "dashboard")
            p.get_by_role("button", name="Teams", exact=True).click()
            for name in ("solo", "advanced", "balanced"):
                p.locator("#pick").select_option(name)
                expect(p.locator("#access")).to_have_attribute("data-ready",name)
                team = self.command("team","show",name)["settings"]
                expect(p.get_by_label("Concurrent agents")).to_have_value(str(team["maxActiveAgents"]))
                expect(p.locator("[data-worker]")).to_have_count((1+len(team["specialists"]))*2)
            self.shot(p, "teams")
            p.get_by_role("button", name="New team").click()
            expect(p.locator("#access")).to_contain_text("1 of 1")
            p.get_by_label("Enable Proof reviewer").click()
            p.get_by_label("Concurrent agents").select_option("2")
            p.get_by_label("Proof reviewer reasoning").select_option("max")
            p.get_by_label("Proof reviewer model").select_option("gpt-6-luna")
            expect(p.locator("#access")).to_contain_text("reasoning effort")
            expect(p.get_by_label("Proof reviewer reasoning")).to_have_value("")
            p.get_by_label("Proof reviewer reasoning").select_option("medium")
            expect(p.locator("#access")).to_contain_text("2 of 2")
            p.get_by_role("button", name="Save as",exact=True).click()
            key = self.save_copy(p, "Test & check")
            settings = self.command("team","show",key)["settings"]
            assert settings["specialists"] == {"proof_reviewer":dict(model="gpt-6-luna",reasoningEffort="medium")}
            self.command("run","select","--team",key)
        with self.open("--limit","1","--unavailable-model","gpt-6-luna") as p:
            p.get_by_role("button", name="Teams", exact=True).click()
            expect(p.locator("#pick")).to_have_value(key)
            expect(p.locator("#access")).to_contain_text("1 of 2")
            expect(p.locator("#access")).to_contain_text("Model unavailable")
            expect(p.locator("#access")).to_contain_text("Pending")
            p.get_by_role("button",name="Dark mode").click()
            p.set_viewport_size({"width":390, "height":844})
            self.shot(p,"teams-dark")
            p.get_by_label("Concurrent agents").select_option("1")
            saved_id = self.save_revision(p, p.get_by_role("button", name="Save changes", exact=True), 2)
            assert saved_id == key
            expect(p.locator("#access")).to_have_attribute("data-ready", key)
            expect(p.locator("#access")).to_contain_text("1 of 1")
            assert self.command("team","show",key)["settings"]["maxActiveAgents"] == 1
            assert p.evaluate("document.documentElement.scrollWidth <= innerWidth")
        return key

    def research(self, profile, team):
        with self.open() as p:
            p.get_by_text("Inspect target").click()
            expect(p.locator("#detail")).to_contain_text("catalogue/alpha/r/x")
            for field,value in (("researchMode","quick"),("searchStrategy","quick-wins")):
                p.locator(f'[name="{field}"]').select_option(value)
                expect(p.locator("#targets")).to_contain_text("Apply these settings")
                p.get_by_text("Apply settings").click()
                expect(p.locator("#detail")).to_contain_text("Exact target")
                run = self.command("run","preview")
                assert run["teamId"] == team and run["profileId"] == profile
                assert run[field] == value and run["researchMode"] == "quick"
            expect(p.locator("#detail")).to_contain_text("extra/beta")
            p.get_by_label("Find target").fill("alpha/r/x")
            p.get_by_role("button",name="Search",exact=True).click()
            expect(p.locator("#detail")).to_contain_text("catalogue/alpha/r/x")
            p.get_by_text("Simulate plan").click()
            expect(p.locator("#result")).to_contain_text("Pending")
            assert "undefined" not in p.locator("#view").inner_text()
            self.shot(p,"research")
            p.locator("#tokens").fill("1")
            expect(p.locator("#result")).to_be_empty()
            p.get_by_text("Simulate plan").click()
            expect(p.locator("#notice")).to_contain_text("budget")
            p.locator("[name=profileId]").select_option("deep-research")
            p.locator("[name=teamId]").select_option("balanced")
            p.get_by_text("Apply settings").click()
            expect(p.locator("#detail")).to_contain_text("extra/beta")
            p.set_viewport_size({"width":390,"height":844})
            assert p.evaluate("document.documentElement.scrollWidth <= innerWidth")
        run = self.command("run","preview")
        assert run["profileId"]=="deep-research" and run["teamId"]=="balanced"

    def history(self):
        history, snapshot = self.dir/"history", self.dir/"pinned"
        self.command("snapshot","sample","--output",snapshot)
        self.command("vault","init",history)
        self.command("vault","record",history,snapshot,"catalogue/alpha","examples/attempt.json",
                     "examples/targets.json","--assumptions","positive n")
        self.command("vault","rebuild",history)
        original = (history/"history.sqlite").read_bytes()
        with self.open("--vault",history,"--snapshot",snapshot,"--evidence","examples/verdict.json") as p:
            p.get_by_text("enumerate small naturals").click()
            expect(p.locator("#attempt")).to_contain_text("the search has no upper bound")
            p.get_by_label("Search history").fill("enumerate")
            p.get_by_role("button", name="Search",exact=True).click()
            expect(p.locator("#attempt")).to_contain_text("enumerate small naturals")
            p.locator("#assumptions").fill("positive n")
            p.get_by_text("Verify and resume").click()
            expect(p.locator("#resume")).to_contain_text("prove contradiction")
            self.shot(p,"vault")
            p.locator("#assumptions").fill("all n")
            expect(p.locator("#resume")).to_be_empty()
            p.get_by_text("Verify and resume").click()
            expect(p.locator("#resume")).to_contain_text("Revalidation required")
            p.get_by_role("button", name="Insights",exact=True).click()
            expect(p.locator("#view")).to_contain_text("0 of 1 records measured")
            expect(p.locator("#view")).to_contain_text("reductions/fixture.R1.lean")
            assert "undefined" not in p.locator("#view").inner_text()
            self.shot(p,"insights")
        assert (history/"history.sqlite").read_bytes()==original


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--channel", choices=("msedge", "chrome"))
    parser.add_argument("--measure", action="store_true")
    parser.add_argument("--screenshots", type=Path)
    args = parser.parse_args()
    with TemporaryDirectory() as tmp, sync_playwright() as pw:
        browser = pw.chromium.launch(channel=args.channel, headless=True)
        try:
            app = Demo(Path(tmp), browser, args.screenshots)
            app.research(app.profiles(), app.teams())
            app.history()
            if args.measure:
                # Create the independent population in one process. The test only uses the public UI to open it.
                def generate(kind):
                    code = """from lts_research.store import Store
from pathlib import Path
import json,sys
kind = sys.argv[2]
with Store(Path(sys.argv[1])) as db:
    base = db.get(kind,'deep-research' if kind=='profile' else 'advanced')['settings']
    print(json.dumps([db.save(kind,dict(base,name=f'{kind}-{i}'))['id'] for i in range(100)]))"""
                    return json.loads(subprocess.check_output([sys.executable, "-B", "-c", code,
                                                              app.dir/"settings", kind]))
                app.measure("profile",lambda:generate("profile"))
                app.measure("team",lambda:generate("team"))
            print("Passed browser checks", browser.version)
        finally:
            browser.close()


if __name__ == "__main__":
    main()
