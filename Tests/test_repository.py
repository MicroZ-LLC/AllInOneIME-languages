"""The workflow file, and what no file of this repository may say. The files are only read.

PACKS_CHECK_PINS=1 also refuses an action pinned by a placeholder of zeros: for a check before publishing."""
import os
import re
import subprocess
import unittest

from support import REAL_GIT, ROOT, read

WORKFLOWS = os.path.join(ROOT, ".github/workflows")
ONLY_BY_TIME_OR_HAND = "github.event_name == 'schedule' || github.event_name == 'workflow_dispatch'"
CHECKOUT = re.compile(r"- uses: actions/checkout@\S+\n        with:\n          persist-credentials: false\n")


def plain(text):
    """The workflow without its comments."""
    return re.sub(r"(?m)(^|\s)#.*$", "", text)


def jobs(text):
    """The text of each job by its name. The file is plain: two spaces for each level."""
    parts = re.split(r"(?m)^  ([\w-]+):[ ]*\n", text.split("\njobs:\n", 1)[1])
    return dict(zip(parts[1::2], parts[2::2]))


def rights(text, indent):
    """The permissions at one level: a dict, a word like write-all, or None if they are not given."""
    found = re.search(r"(?m)^%spermissions:[ ]*(.*)\n((?:%s  .*\n)*)" % (indent, indent), text)
    if not found:
        return None
    return found.group(1).strip() or dict(re.findall(r"([\w-]+):[ ]*([\w-]+)", found.group(2)))


def may_write(permissions):
    return permissions == "write-all" or isinstance(permissions, dict) and "write" in permissions.values()


def problems(text, zeros=False):
    """What is wrong with a workflow file."""
    found, text = [], plain(text)
    head, triggers = text.split("\njobs:\n")[0], text.split("\non:", 1)[1].split("\npermissions:")[0]
    if rights(head + "\n", "") != {"contents": "read"}:
        found.append("the permissions at the top are not contents: read")
    if re.search(r"\bsecrets\b", text):
        found.append("a secret is named")
    if re.search(r"pull_request_target|workflow_run|issue_comment", triggers):
        found.append("a trigger that gives a pull request's code a writing token")
    for name, job in jobs(text).items():
        if may_write(rights(job, "    ")):
            condition = re.search(r"(?m)^    if: (.*)$", job)
            if not condition or condition.group(1).strip() != ONLY_BY_TIME_OR_HAND:
                found.append("%s may write and does not run only by schedule and workflow_dispatch" % name)
        elif "github.token" in job or "GITHUB_TOKEN" in job:
            found.append("%s has a token and needs none" % name)
        if job.count("actions/checkout@") != len(CHECKOUT.findall(job)):
            found.append("%s leaves its token in the checkout" % name)
    for action in re.findall(r"uses:[ ]*(\S+)", text):
        pin = action.partition("@")[2]
        if not re.fullmatch(r"[0-9a-f]{40}", pin):
            found.append("%s is not pinned by a commit" % action)
        elif zeros and not pin.strip("0"):
            found.append("%s has a placeholder for its commit" % action)
    return found


class Workflow(unittest.TestCase):
    def setUp(self):
        self.text = read(os.path.join(WORKFLOWS, "packs.yml"))

    def test_every_workflow_is_in_order(self):
        for name in sorted(os.listdir(WORKFLOWS)):
            with self.subTest(name):
                self.assertEqual(problems(read(os.path.join(WORKFLOWS, name))), [])

    @unittest.skipUnless(os.environ.get("PACKS_CHECK_PINS"), "placeholders are refused only with PACKS_CHECK_PINS=1")
    def test_no_action_has_a_placeholder_for_its_commit(self):
        self.assertEqual(problems(self.text, zeros=True), [])

    def test_only_the_schedule_and_a_start_by_hand_reach_the_job_that_writes_issues(self):
        writing = [name for name, job in jobs(plain(self.text)).items() if may_write(rights(job, "    "))]
        self.assertEqual(writing, ["upstream"])
        job = jobs(plain(self.text))["upstream"]
        self.assertEqual(rights(job, "    "), {"contents": "read", "issues": "write", "actions": "write"})
        self.assertIn("run: Scripts/upstream.sh", job)

    def test_the_tests_run_in_a_job_of_their_own_that_only_reads(self):
        job = jobs(plain(self.text))["scripts"]
        self.assertEqual(rights(job, "    "), {"contents": "read"})
        self.assertRegex(job, r"runs-on: ubuntu-24\.04\n")
        self.assertRegex(job, r"- run: make test\n")

    def test_each_mistake_in_a_workflow_is_found(self):
        pin = re.search(r"actions/checkout@([0-9a-f]{40})", self.text).group(1)
        for what, old, new in (
                ("write at the top", "permissions:\n  contents: read", "permissions:\n  contents: write"),
                ("write-all at the top", "permissions:\n  contents: read", "permissions: write-all"),
                ("no permissions at the top", "permissions:\n  contents: read\n\njobs", "jobs"),
                ("a secret", "- run: make check-index", "- run: make check-index\n        env:\n          K: ${{ secrets.KEY }}"),
                ("all secrets", "- run: make check-index", "- run: echo ${{ toJSON(secrets) }}"),
                ("another trigger", "  pull_request:\n", "  pull_request_target:\n"),
                ("a writing job without a condition", "    if: %s\n" % ONLY_BY_TIME_OR_HAND, ""),
                ("a writing job for every event", ONLY_BY_TIME_OR_HAND, ONLY_BY_TIME_OR_HAND + " || true"),
                ("a writing job for pull requests", "github.event_name == 'schedule'", "github.event_name == 'pull_request'"),
                ("a build that may write", "    timeout-minutes: 120\n", "    timeout-minutes: 120\n    permissions:\n      contents: write\n"),
                ("a build that may write all", "    timeout-minutes: 120\n", "    timeout-minutes: 120\n    permissions: write-all\n"),
                ("a token kept in the checkout", "          persist-credentials: false\n", ""),
                ("a tag for a commit", "@" + pin, "@v5"), ("a short commit", "@" + pin, "@" + pin[:12])):
            with self.subTest(what):
                self.assertIn(old, self.text)
                self.assertNotEqual(problems(self.text.replace(old, new, 1)), [])
        zeros = self.text.replace(pin, "0" * 40)
        self.assertEqual(problems(zeros), [])
        self.assertNotEqual(problems(zeros, zeros=True), [])


# In pieces, so that this file does not have them.
PRIVATE = {
    "a folder of a person": re.compile("/(" + "Users|home)/[A-Za-z0-9_.$-]"),
    "a temporary folder": re.compile("/private" + "/tmp"),
    "a folder for reference files": re.compile(r"(?<![A-Za-z0-9])_" + r"ref(?![A-Za-z0-9_])"),
    "a computer": re.compile(r"(?i)\b[a-z0-9]+(['’]s |s?-)(imac|macbook|mac-?mini|mac-?studio)(-pro|-air)?(-\d+)?(\." + r"local)?\b"),
    "a computer on the local network": re.compile(r"(?i)\b[a-z0-9-]+\." + r"local\b(?!\.)"),
}


def private(text):
    return [what for what, pattern in PRIVATE.items() if pattern.search(text)]


def repository_files():
    if os.path.exists(os.path.join(ROOT, ".git")) and REAL_GIT:
        listed = subprocess.run([REAL_GIT, "-C", ROOT, "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
                                stdout=subprocess.PIPE, check=True).stdout
        return sorted(name for name in os.fsdecode(listed).split("\0") if name and os.path.isfile(os.path.join(ROOT, name)))
    return sorted(os.path.relpath(os.path.join(base, name), ROOT) for base, folders, names in os.walk(ROOT) for name in names
                  if not {"build", "__pycache__", ".git"} & set(os.path.relpath(base, ROOT).split(os.sep)))


class Private(unittest.TestCase):
    def test_no_file_names_a_computer_a_private_path_or_a_reference_folder(self):
        names = repository_files()
        self.assertIn("Makefile", names)
        for name in names:
            with open(os.path.join(ROOT, name), encoding="utf-8", errors="replace") as file:
                found = private(name + "\n" + file.read())
            if found:
                with self.subTest(name):
                    self.fail("%s names %s" % (name, ", ".join(found)))

    def test_each_kind_of_private_text_is_found_and_ordinary_text_is_not(self):
        for text in ("see /" + "Users/ann/x", "/" + "home/ann", "/private" + "/tmp/x", "cp _" + "ref/a b", "x/_" + "ref/y", "Anns-Mac" + "Book-Pro",
                     "Ann" + "'s iM" + "ac", "anns-mac" + "-mini." + "local"):
            with self.subTest(text):
                self.assertNotEqual(private(text), [])
        for text in ("done_" + "refs=x", "the owner" + "'s Mac", "GitHub" + "'s Mac", "https://example.com/homepage", "local x"):
            with self.subTest(text):
                self.assertEqual(private(text), [])


if __name__ == "__main__":
    unittest.main()
