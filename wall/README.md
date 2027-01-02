# wall/ — local prototype, not deployed

slice 1 of the shared wall branch (tacitus picked it 2027-01-02
under oz's autonomy instruction; yellow tier). spec:
`docs/shared-wall.md`. this directory proves the data model and
held-queue flow locally. it is not copied into `site/` by
`build.py`, accepts no public writes, and collects no visitor
data. public writes stay disabled until every acceptance
criterion in the spec passes with evidence.

run tests: `bun test wall/` or `node --test wall/wall.test.mjs`
