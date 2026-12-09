# Price gate: official AWS prices for option C (read 26 and 27 Nov 2026)

The reads were made on 26 Nov 2026, except where a section gives another date (section 17 on 27 Nov). D46 records a new read of the Porkbun page on 28 Nov. Region is Sydney (ap-southeast-2) unless stated.

**PL** = AWS Price List bulk API, Sydney CSV, at `https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/<Service>/current/ap-southeast-2/index.csv`. The publication date of each file is given.

## 1. EC2 on-demand, Linux, shared tenancy

| Type | USD per hour | Tag |
|---|---|---|
| t4g.small | 0.0212 | [read: PL AmazonEC2, published 2026-11-24] |
| t4g.medium | 0.0424 | [read: PL AmazonEC2] |
| t3.small | 0.0264 | [read: PL AmazonEC2] |
| t3.medium | 0.0528 | [read: PL AmazonEC2] |

- Billing starts with a minimum of one minute at each start, then per second. No instance or data transfer charge while stopped. EBS storage is still charged. [read: https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/how-ec2-instance-stop-start-works.html]

## 2. EBS

| Item | Price | Tag |
|---|---|---|
| gp3 storage | $0.096 per GB-month | [read: PL AmazonEC2] |
| gp3 IOPS above the baseline | $0.006 per IOPS-month | [read: PL AmazonEC2] |
| gp3 throughput above the baseline | $0.048 per MiBps-month | [read: PL AmazonEC2] |
| Snapshot (standard) | $0.055 per GB-month | [read: PL AmazonEC2] |

- Every gp3 volume includes 3,000 IOPS and 125 MB/s at no extra charge. [read: https://aws.amazon.com/ebs/pricing/] The page shows no region for this.

## 3. Public IPv4 and Elastic IP

- In use: $0.005 per hour. Idle: $0.005 per hour. The page says this applies in all commercial regions. It lists no free allowance for public IPv4. [read: https://aws.amazon.com/vpc/pricing/] Same values: [read: PL AmazonVPC, effective 2026-11-17]
- An auto-assigned public IP is released when the instance stops, hibernates or terminates. A new one is assigned at start. [read: https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/using-instance-addressing.html]
- Elastic IPs are charged "whether they are in use ... or idle". The stop/start page says an Elastic IP on a stopped instance is charged. [read: https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/elastic-ip-addresses-eip.html] [read: how-ec2-instance-stop-start-works.html]
- So: auto-assigned IP costs about $0.005 per running hour only. An Elastic IP costs $0.005 per hour, 24/7 (about $3.65 for 730 hours). [inference]

## 4. Data transfer out to the internet

- First 100 GB per month free, "aggregated globally". [read: PL AWSDataTransfer, published 2026-11-19]
- After that: $0.114 per GB for the first 10 TB per month, Sydney. [read: PL AWSDataTransfer]

## 5. AWS Free plan rules

- New accounts get $100 in credits and can earn up to $100 more. The Free plan ends after six months or when the credits are used up, whichever comes first. [read: https://docs.aws.amazon.com/awsaccountbilling/latest/aboutv2/free-tier-plans.html]
- At the end, the account closes automatically. AWS keeps the content for 90 days. You can upgrade within those 90 days to keep the account. [read: free-tier-plans.html] The FAQ says AWS "suspends your account" and erases it after 90 days if not upgraded. The plan cannot be extended past 6 months. [read: https://aws.amazon.com/free/free-tier-faqs/]
- Not included: services and features "that could possibly deplete your credits", or hardware purchases. Examples: Savings Plans, Reserved Instances, some Marketplace offers. Free plan accounts cannot get other promotional credits. [read: free-tier-plans.html]
- The account **upgrades to paid automatically** if you join AWS Organizations, set up Control Tower, join the Partner Network, and some other steps. [read: free-tier-plans.html]
- Free plan accounts get only "Always Free" offers, not short-term trials. Usage above Always Free limits is paid from the credits. [read: https://docs.aws.amazon.com/awsaccountbilling/latest/aboutv2/free-tier.html]
- EC2 types marked Free Tier eligible: t3.micro, t3.small, t4g.micro, t4g.small, t8i.micro, t8i.small, t9g.micro, t9g.small, c7i-flex.large, m7i-flex.large. EBS types eligible: standard, st1, sc1, gp2, gp3. [read: https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/ec2-free-tier-usage.html] The Free Tier compute page lists six of them (no t8i or t9g). [read: https://aws.amazon.com/free/compute/]
- **t3.medium and t4g.medium are not on either list.** [read: same two pages] I found no official page that says plainly whether the Free plan blocks a type that is not eligible. Community posts (re:Post, not official) describe launches being refused or shown as "not eligible under Free Plan". [not read: official confirmation]
- Conflict found: the Terms (updated 9 July 2025) say Free Tier credits expire 12 months after the account opens. The FAQ has both 6 and 12 months in different answers. [read: https://aws.amazon.com/free/terms/] [read: free-tier-faqs]
- No official list was found of exactly which services the Free plan blocks. The Terms link to the free-tier.html page, which does not give such a list. [not read]

## 6. Amazon ECR

- Private storage: $0.10 per GB-month, Sydney. [read: PL AmazonECR, published 2026-11-13]
- Free allowance: 500 MB per month of private storage for one year, for new customers. [read: https://aws.amazon.com/ecr/pricing/] Whether this applies on the Free plan (which has Always Free offers only) is not stated. [inference: may not apply]
- ECR to EC2 in the same region: $0.00 per GB. [read: https://aws.amazon.com/ecr/pricing/]

## 7. Parameter Store and Secrets Manager

| Item | Price | Tag |
|---|---|---|
| Standard parameter, storage | No additional charge | [read: https://aws.amazon.com/systems-manager/pricing/] |
| Standard parameter, standard throughput API calls | No charge | [read: same] |
| Advanced parameter | $0.05 per parameter-month | [read: same] [read: PL AWSSystemsManager] |
| Higher throughput API calls | $0.05 per 10,000 | [read: same] |
| Secrets Manager secret | $0.40 per secret-month, Sydney | [read: PL AWSSecretsManager, published 2026-11-11] |
| Secrets Manager API calls | $0.05 per 10,000, Sydney | [read: PL AWSSecretsManager] |

- SecureString uses KMS. By default it uses the AWS managed key `aws/ssm`. [read: https://docs.aws.amazon.com/systems-manager/latest/userguide/secure-string-parameter-kms-encryption.html]
- KMS: no charge to create or store AWS managed keys. Customer managed key $1 per month. Free tier of 20,000 requests per month across all regions. The request rate shown is only in an example ($0.03 per 10,000). [read: https://aws.amazon.com/kms/pricing/]

## 8. Automatic stop after N hours

- EventBridge Scheduler: first 14,000,000 invocations per month $0, then $1.20 per million in Sydney. [read: PL AWSEvents, published 2026-11-18] The HTML page example uses $1.00 per million (no region named). [read: https://aws.amazon.com/eventbridge/pricing/]
- Scheduler "universal targets" call an AWS API directly (`arn:aws:scheduler:::aws-sdk:<service>:<action>`). Read-only prefixes (get, describe, list, ...) are not supported. `stopInstances` is not on that list. [read: https://docs.aws.amazon.com/scheduler/latest/UserGuide/managing-targets-universal.html] So a schedule can likely call EC2 StopInstances without Lambda. [inference, not tested]
- Lambda: free 1,000,000 requests and 400,000 GB-seconds per month. After that, x86 $0.0000166667 per GB-second and $0.20 per million requests, Sydney. [read: PL AWSLambda, published 2026-11-20] Lambda is Always Free on both plans. [read: https://aws.amazon.com/free/compute/]

## 9. S3 Standard

- $0.025 per GB-month for the first 50 TB, Sydney. [read: PL AmazonS3, published 2026-11-18]
- Added by the T023 audit: the console's template upload at T019 made a second bucket starting with `cf-templates-` (D47). It holds one small template file, so its cost at this price is far below one cent a month [inference]. TEARDOWN.md steps 9 and 10 remove it.

## 10. RDS for PostgreSQL (comparison only)

- db.t4g.micro, Single-AZ, PostgreSQL: $0.025 per hour. [read: PL AmazonRDS, published 2026-11-24]
- gp3 storage: $0.138 per GB-month. [read: PL AmazonRDS] I filtered for Single-AZ, but the row text does not say Single-AZ. [read, with that caveat]
- pgvector is supported. PostgreSQL 18.4 and 18.6 ship pgvector 0.8.2. [read: https://docs.aws.amazon.com/AmazonRDS/latest/PostgreSQLReleaseNotes/postgresql-extensions.html]

## 11. pgvector Docker image on arm64

- The Docker Hub tags API for `pgvector/pgvector` shows linux/amd64 and linux/arm64 for `pg18`, `0.8.7-pg18`, `pg18-trixie` and `pg18-bookworm` (updated 2026-11-12), and for older pg18 tags. [read: https://hub.docker.com/v2/repositories/pgvector/pgvector/tags/?name=pg18]

## 12. AWS Budgets

- Monitoring and notifications are free. The first two action-enabled budgets are free each month, then $0.10 per day for each extra one. Reports cost $0.01 each. [read: https://aws.amazon.com/aws-cost-management/aws-budgets/pricing/]
- A budget action can target specific EC2 or RDS instances. Valid subtypes: `STOP_EC2_INSTANCES | STOP_RDS_INSTANCES`. A region is required. It can run automatically or wait for approval. [read: https://docs.aws.amazon.com/cost-management/latest/userguide/budgets-controls.html] [read: https://docs.aws.amazon.com/cost-management/latest/userguide/budgets-action-configure.html] [read: https://docs.aws.amazon.com/aws-cost-management/latest/APIReference/API_budgets_SsmActionDefinition.html]
- Budget actions react to cost or usage thresholds. They are not a timer. [inference]

## 13. Added after the PR #35 review

- S3 requests, Sydney: USD 0.0055 per 1,000 PUT, COPY, POST or LIST requests, and USD 0.0044 per 10,000 GET requests. [read: PL AmazonS3, by the PR #35 reviewer, 26 Nov 2026]
- Session Manager: "No additional charges" for EC2 instances. [read: https://aws.amazon.com/systems-manager/pricing/, by the PR #35 reviewer]
- Bedrock model prices are not repeated here. They are in `config/prices.json` (DeepSeek V3.2 and Titan, Sydney, read 24 and 25 Nov 2026, D12).
- An EBS-backed instance stops by default when it is shut down from its operating system. [read: EC2 User Guide, "Change instance initiated shutdown behavior", by the PR #35 reviewer]
- IAM roles, the GitHub OIDC provider and the IMDS hop limit are read in section 15.
- HTTPS (owner's choice, research R9 option B): the Elastic IP price is read above (USD 0.005 per hour, also while stopped). The domain and DNS prices are read in section 14. The Free plan rules, the domain at Porkbun, and the Caddy and Let's Encrypt documentation are read in section 17 (T016).

## 14. Domain, DNS and exchange rate (read 26 Nov 2026, after the owner chose a domain and a fixed IP)

- Route 53 hosted zone: USD 0.50 per hosted zone per month (first 25 zones), not prorated for part of a month. Standard DNS queries: USD 0.40 per million. [read: https://aws.amazon.com/route53/pricing/]
- Route 53 domain prices, per year, registration and renewal: `.com` USD 16.00, `.net` 17.00, `.org` 16.00, `.dev` 17.00, `.xyz` 19.00, `.info` 30.00, `.link` 5.00, `.click` 3.00. The `.com.au`, `.net.au` and `.au` rows show USD 21.00 in the first price column, but their other columns differ from the rest, so check those rows again before choosing one. [read: the "full list of current standard pricing by TLD" PDF linked from the Route 53 pricing page. Text decoded locally from the downloaded file. The list's text shows no date. Its file name is `Amazon_Route_53_Domain_Registration_Pricing_20140731.pdf` at d32ze2gidvkk54.cloudfront.net, linked as "current standard pricing" on 26 Nov 2026.]
- The same list says: "Promotional Credit cannot be used for Amazon Route 53 domain name registration fees or charges." So the domain is most likely paid in money, not from the Free plan credits [inference: assumes the Free plan credits count as promotional credit]. Section 17 settles it: the domain is bought at Porkbun instead.
- Exchange rate: 1 AUD = 0.6594 USD on 25 Nov 2026, so 1 USD is about 1.5165 AUD. [read: https://www.rba.gov.au/statistics/frequency/exchange-rates.html. The inverse is arithmetic]

## 15. CloudFormation and IAM (read 26 Nov 2026, after the owner chose CloudFormation)

- CloudFormation: "no additional charge for using AWS CloudFormation with resource providers in the following namespaces: AWS::*". You pay for the resources it creates. Charges apply only to third-party or private resource types and custom hooks. [read: https://aws.amazon.com/cloudformation/pricing/]
- IAM: "IAM is offered at no additional charge." IAM Access Analyzer's custom policy checks and unused access analysis are paid features, and this plan does not use them. [read: https://aws.amazon.com/iam/faqs/]
- `AWS::SSM::Parameter`: "Parameters of type `SecureString` are not supported by AWS CloudFormation." So the access code and the database password are created by the owner in the console. [read: https://docs.aws.amazon.com/AWSCloudFormation/latest/TemplateReference/aws-resource-ssm-parameter.html]
- `AWS::Budgets::Budget` and `AWS::Budgets::BudgetsAction` exist. Action types: `APPLY_IAM_POLICY`, `APPLY_SCP_POLICY`, `RUN_SSM_DOCUMENTS`. `RUN_SSM_DOCUMENTS` takes Subtype `STOP_EC2_INSTANCES`, with InstanceIds and Region required. `Subscribers` is required, with at least one EMAIL or SNS address. [read, by the PR #37 reviewer: the SsmActionDefinition and Subscriber pages] Cost filters include `Service`. Whether a filter can leave out one service: not confirmed. [read: the two resource pages and the BudgetData property page]
- `AWS::EC2::Instance` `MetadataOptions.HttpPutResponseHopLimit` takes 1 to 64, so a template can set 2. The EC2 guide says: "In a container environment, a hop limit of `1` can cause issues." [read: aws-properties-ec2-instance-metadataoptions.html, configuring-instance-metadata-options.html]
- `AWS::IAM::OIDCProvider` exists, for the GitHub OIDC provider. [read: aws-resource-iam-oidcprovider.html]
- A CloudFormation resource type for registering a domain: not determined. The domain is a manual owner purchase anyway (a payment).

## 16. GitHub Actions (read 26 Nov 2026, for T009)

- **Included usage on GitHub Free, private repository:** "$12 USD" a month of included compute usage, "expressed as a monetary amount, not a fixed number of minutes". Linux 2-core x64 costs USD 0.006 a minute (about 2,000 minutes for USD 12). Linux 2-core arm64 costs USD 0.005 a minute. [read: https://docs.github.com/en/billing/managing-billing-for-your-products/managing-billing-for-github-actions/about-billing-for-github-actions] The page's worked example uses the Team plan, so the Free figure is read from its plan table, and a check of the owner's own Billing page is still useful.
- **Native arm64 runner:** `ubuntu-24.04-arm` (2 vCPU, 8 GB, arm64) is listed under "Standard GitHub-hosted runners for private repositories". These runners "draw from your GitHub account's included compute usage, and are then charged at the per-minute rates". [read: https://docs.github.com/en/actions/reference/runners/github-hosted-runners] T009 builds on it, so no QEMU emulation is needed.
- **Cost of the build job:** one arm64 build per pull request and per push to `main`. The first run took 34 seconds with no build cache [tested: PR #58, run 45793359485]. Jobs are billed in whole minutes [inference], so about 1 minute, or USD 0.005, a build. 100 builds a month would cost about USD 0.50, inside the included USD 12 [inference].
- **Pinning:** "Pin actions to a full-length commit SHA." A tag "can be moved or deleted if a bad actor gains access to the repository storing the action." [read: https://docs.github.com/en/actions/security-for-github-actions/security-guides/security-hardening-for-github-actions]
- **Docker actions:** the Docker multi-platform page uses `docker/setup-buildx-action@v4`, `docker/build-push-action@v7` and `docker/login-action@v4`. [read: https://docs.docker.com/build/ci/github-actions/multi-platform/] T009 pins setup-buildx v4.4.1 and build-push v7.4.0 (the latest releases on 26 Nov 2026, from GitHub's API).
- **OIDC to AWS (for the push job and T011):** the push job needs `permissions: id-token: write`. The audience is `sts.amazonaws.com` with the official action `aws-actions/configure-aws-credentials`. The branch subject has the form `repo:OWNER/REPO:ref:refs/heads/BRANCH`. **But** repositories "created after July 15, 2026" use a subject with IDs, such as `repo:octo-org@123456/octo-repo@456789:ref:refs/heads/octo-branch`. This repository was created in November 2026 (first commit 24 Nov 2026 [tested: git log]), so T011's trust condition must use the ID form. The IDs are read with `gh api` before T011. [read: https://docs.github.com/en/actions/security-for-github-actions/security-hardening-your-deployments/configuring-openid-connect-in-amazon-web-services]

## 17. Open facts read for T016 (27 Nov 2026)

Read by research agents and checked by the building session on the key quotes (the CreateBudget sentence, the Route 53 hosted zone and credits sentences, the "Registrar-Global" line, and the Porkbun and Cloudflare pages). Decision: docs/DECISIONS.md, D39.

- **Domain on the Free plan.** "You can't use AWS credits to pay the fee for registering a new domain with Route 53." [read: https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/domain-register.html] The Free plan promises "No charges incur during usage" [read: free-tier-plans.html]. No page says in those words that a domain needs the Paid plan [not found]. So a Route 53 domain would likely need money the Free plan cannot charge, or an upgrade, which rule 4 forbids [inference].
- **Hosted zone.** "Route 53 automatically creates a hosted zone for the domain" when the domain is registered in Route 53 [read: the same page]. To create one by hand: "Hosted zones", "Create hosted zone", Type "Public Hosted Zone", "Create" [read: https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/CreatingHostedZone.html]. The four name servers are under "Name servers" in "Hosted zone details" [read: https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/migrate-dns-domain-in-use.html].
- **Budget filter.** "Either `FilterExpression` and `Metrics` or `CostFilters` and `CostTypes`, not both or a different combination." [read: https://docs.aws.amazon.com/aws-cost-management/latest/APIReference/API_budgets_CreateBudget.html] The template needs `CostTypes` to keep credits out (D35), so it cannot add a `Not` filter. No page names the billing service of a domain charge. The bill shows it "under the **Registrar-Global** sub-section" [read: https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/troubleshooting-multiple-invoices.html].
- **Registrars compared** (`.com`, per year, registration and renewal):
  - Porkbun USD 11.81 and 11.81 (the renewal figure is corrected in D45: later years can rise about 7% a year), ICANN fee included, free WHOIS privacy, custom name servers allowed, card or PayPal (PayPal not for automatic renewals), auto renew on by default and can be turned off, two-factor sign-in, "ICANN accredited" [read: porkbun.com/tld/com, /about, /support/payment_options, /security, kb.porkbun.com articles 22 and 70].
  - Namecheap USD 15.98 registration and 19.98 renewal from 1 Nov 2026, plus the USD 0.20 ICANN fee, custom name servers allowed [read: Namecheap knowledgebase. Its main price and terms pages refused the reader, so not read].
  - Cloudflare Registrar USD 11.17 and 11.17, but "No, all domains on Cloudflare Registrar use Cloudflare nameservers" [read: https://developers.cloudflare.com/registrar/faq/], so it cannot point at a Route 53 zone.
  - Whether Australian GST is added: not found on any of the three. The checkout shows it.
- **Elastic IP.** For accounts made with the newer "AWS Settings" sign-up, the Free plan's policy allows `ec2:*` and does not deny `ec2:AllocateAddress` [read: https://docs.aws.amazon.com/accounts/latest/reference/scps-and-rcps-for-projects.html]. The owner's account is a classic sign-up (owner, 27 Nov 2026), and for it no official page says [not found]. So the owner checks it before the purchase: "Elastic IPs", "Allocate Elastic IP address" [read: https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/working-with-eips.html], then "Actions", "Release Elastic IP addresses", "Release" [read: https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/using-instance-addressing-eips-releasing.html]. The charge applies "whether they are in use ... or idle" [read: the allocate page].
- **Porkbun account and domain settings** (PR #67 review): two-factor with a security key, an authenticator app or email, plus one-time backup codes [read: porkbun.com/security]. WHOIS privacy is "enabled by default" [read: kb.porkbun.com article 97]. The lock icon in Domain Management shows the transfer lock, green when locked [read: kb.porkbun.com article 27]. Whether a new domain is locked by default: not found. To point the domain back: "Use Our Default Nameservers", then "Save Nameservers" [read: kb.porkbun.com article 63].
- **ECR allowance.** Free plan accounts "only have `Always Free` offerings active" [read: https://docs.aws.amazon.com/awsaccountbilling/latest/aboutv2/tracking-free-tier-usage.html]. ECR's 500 MB is a one-year offer for new customers [read: aws.amazon.com/ecr/pricing/], so it most likely does not apply [inference].
- **Credits and the plan end.** "Your free account plan ends after six months or when your credits are fully used" [read: free-tier-plans.html]. "after 184 days" [read: https://docs.aws.amazon.com/accounts/latest/reference/view-billing-information.html]. The FAQ and the Terms still give both 6 and 12 months for the credits themselves [read: free-tier-faqs, free/terms].
- **Credit balance.** Shown on the Billing and Cost Management console home [read: free-tier-plans.html], and per credit on the "Credits" page as "Amount remaining" [read: useconsolidatedbilling-credits.html].
- **Caddy.** "Automatic HTTPS provisions TLS certificates for all your sites and keeps them renewed." It needs the domain's A record pointing at the server, ports 80 and 443 open, and a data directory that is "writeable and persistent" [read: https://caddyserver.com/docs/automatic-https]. It "redirects HTTP to HTTPS for you" [read: same page]. `deploy/compose.aws.yml` keeps `/data` in a named volume, as the Caddy docs show [read: https://caddyserver.com/docs/running]. Every directive in `deploy/Caddyfile` matches its docs page [read: the options, header and reverse_proxy pages].
- **Let's Encrypt limits.** "Up to 5 certificates can be issued per exact same set of identifiers every 7 days." "Up to 50 certificates can be issued per registered domain ... every 7 days." "Up to 5 authorization failures per identifier ... every hour." [read: https://letsencrypt.org/docs/rate-limits/]
- **Console names.** The "(from memory)" names in the owner guides match the official AWS and GitHub guides, except two, now fixed: "Show decrypted value" is "Show" [read: Parameter Store "Create a parameter (console)"], and "Billing" is "Billing and Cost Management" [read: Billing guide "Viewing your bill"]. The live console can still differ from the guides, so the "(from memory)" marks stay until the owner sees each screen.

## Not found or not confirmed

1. An official statement on whether a Free plan account can launch t3.medium or t4g.medium. Neither is on the official eligible lists. (Not needed: t4g.small fits, D38.)
2. An official list of the services that the Free plan blocks on a classic sign-up account.
3. Settled as "most likely not" in section 17: whether the ECR 500 MB one-year allowance applies on the Free plan.
4. The general KMS request price (only an example figure was found).
5. Whether the credits cover public IPv4, data transfer and EBS line by line. The FAQ says only "participating services".
6. The Free plan credit expiry: 6 or 12 months. Official pages still disagree (section 17). The plan itself ends after 6 months.
7. Whether a classic Free plan account may allocate an Elastic IP (section 17). The owner checks it before the domain purchase (DOMAIN_STEPS.md steps 2 and 3). Settled in D46: it may.
8. The billing service name of a Route 53 domain charge (section 17). Not needed, because the domain is bought at Porkbun.
