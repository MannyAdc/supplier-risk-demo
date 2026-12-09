# Restore: rebuild the demo, and the special cases (FR-015, research R13 and R14)

Everything needed to rebuild is kept outside AWS: the code and deploy files on GitHub, and your own copy of `filings.dump`. The owner does every step (AGENTS.md rule 7). Button and menu names marked "(from memory)" have not been checked on the real console yet. Steps that delete something say so at the start.

## Rebuild in the same or a new AWS account

1. Check your copy of the dump: `Get-FileHash filings.dump -Algorithm SHA256` must match the SHA-256 in docs/DECISIONS.md. Upper or lower case letters do not matter.
2. In a new account, check first whether a GitHub OIDC provider exists: **"IAM"**, **"Identity providers"** (from memory). If one exists, give its ARN as ExistingOidcProviderArn in OWNER_STEPS.md step 15.
3. In a new account, the domain stays at Porkbun, but its hosted zone stays in the old account. Ask Claude first. Then make a hosted zone in the new account and put its four name servers at Porkbun: DOMAIN_STEPS.md steps 12 to 21. Once the new name servers show, delete the old account's zone (TEARDOWN.md steps 14 and 15), or it keeps costing USD 0.50 a month.
4. If the old stack still exists, tear it down first with TEARDOWN.md, steps 1 to 7. If the two parameters already exist, keep them: OWNER_STEPS.md step 4 then skips them.
5. Follow OWNER_STEPS.md from the start. It creates the stack again and uploads the dump.
6. Switch the instance on. boot.sh restores the dump at the first start (restore_db.sh) and then starts the API. Caddy asks Let's Encrypt for a new certificate, because the new instance has none. Let's Encrypt limits how often one domain gets new certificates, so avoid many rebuilds in a row [inference].

## Change the database password

Postgres reads the password only on its first start with an empty data folder (docs/DECISIONS.md, D36). So never change the parameter alone: the API would send the new password, the database would expect the old one, and `/health` would keep answering "starting".

7. First check that `filings.dump` is in the bucket: in **"S3"** (from memory), open the bucket named in the DumpBucketName output. boot.sh restores it into the new empty database. If it is missing, upload it first (OWNER_STEPS.md steps 32 to 34).
8. Switch the instance on, wait 5 minutes [inference], then **"EC2"**, **"Instances"**, select it, **"Connect"** (from memory). Choose **"SSM Session Manager"**, keep the tab **"In web browser"** [tested by the owner, seen in a screenshot], press **"Connect"** at the bottom (from memory). A terminal opens in a browser tab [tested by the owner, seen in a screenshot].
9. Remove the containers: `sudo docker ps -aq --filter label=com.docker.compose.project=procrisk | xargs -r sudo docker rm -f`
10. This deletes the whole database. It cannot be undone, but boot.sh restores it from the dump. Remove the database volume: `sudo docker volume rm procrisk_pgdata` (the project name plus `_pgdata`, as `docker compose config` shows it [tested]; `sudo docker volume ls` lists it).
11. In **"Parameter Store"** (from memory), change `/proc-risk-assess/db-password` to a new value from OWNER_STEPS.md step 3's command.
12. Restart the instance: **"Instance state"**, **"Reboot instance"** (from memory). boot.sh then starts an empty database with the new password and restores the dump into it. A reboot also starts a new spending period and a new 4-hour stop.

## After a database restore while the API runs

`/health` keeps the chunk count from its first check (PR #53 review). So after any restore that the API did not wait for, restart the API.

13. The simplest way: restart the instance (step 12). boot.sh recreates every container with fresh settings.
14. Running `/opt/procrisk/restore_db.sh` by hand in Session Manager needs every value that boot.sh sets, because Compose reads the whole compose file even to reach the database. A restart is easier and safer.

## A change to the template's user data

15. A change to `procrisk-start`, the systemd units or the Compose version in the template reaches only a new instance: on a restart, user data scripts are not run (docs/DECISIONS.md, D37).
16. For such a change, tear the stack down (TEARDOWN.md, steps 1 to 7) and create it again (steps 1 to 6 above). This restores the dump again and asks Let's Encrypt for a new certificate.
17. Changes to files in `deploy/` (boot.sh, restore_db.sh, compose.aws.yml, the Caddyfile) need no new instance: they come from the chosen image (`/proc-risk-assess/image-tag`) at every start. A change reaches the server once you release its commit (OWNER_STEPS.md, "Later").
