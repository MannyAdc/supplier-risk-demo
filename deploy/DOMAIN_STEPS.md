# Domain steps: buy the domain and point it at Route 53 (M3 task T018)

The owner does every step here (AGENTS.md rule 7). Buying the domain is a payment and your own decision. Claude checks each result you report before you go on. Do these steps before `deploy/OWNER_STEPS.md`, because the deploy needs the demo's address and the hosted zone ID.

Why this setup (docs/DECISIONS.md, D39 and D45): the domain is bought at Porkbun, outside AWS, because AWS credits cannot pay for a Route 53 domain and the Free plan must not be upgraded. The address book (DNS) stays in a Route 53 hosted zone, so the CloudFormation template keeps writing the record that points the demo's subdomain at the server. Other projects can use the same domain later.

**Important:** before the Free plan ends, do the last step of this guide. Otherwise the domain could be taken over after the AWS account closes.

Button names marked [read] come from the official help pages, read on 27 Nov 2026. A name marked "(from memory)" is not checked. If a name on screen differs, use the one on screen and tell Claude, so this file can be fixed.

## Steps

1. Choose two names: a `.com` domain with no personal details in it, and a subdomain of it for this demo, for example `riskfilings.yourdomain.com`. You buy only the domain. The subdomain costs nothing: it is one DNS record that the stack writes (D45). Send both to Claude first if you want a second opinion.
2. Check first that AWS lets this account have a fixed IP. No official page says so for a classic Free plan account. In the AWS console, region Sydney, open EC2, choose **"Elastic IPs"** [read], then **"Allocate Elastic IP address"** [read], keep Amazon's pool, and confirm. If AWS refuses or asks you to upgrade, stop: do not upgrade, do not buy the domain, and tell Claude.
3. Release it at once: select the address, choose **"Actions"** [read], **"Release Elastic IP addresses"** [read], then **"Release"** [read]. AWS charges for an Elastic IP "whether they are in use ... or idle" [read: EC2 guide], USD 0.005 an hour, so a few minutes cost well under one cent [inference].
4. Open porkbun.com and create an account. Use an email address you will keep using: codes and renewal notices go there [inference].
5. Turn on two-factor sign-in with a security key or an authenticator app, and keep the one-time backup codes somewhere safe [read: Porkbun "Security" page].
6. Search for the domain. A normal `.com` costs USD 11.81 for the first year, with the ICANN fee included [read: Porkbun .com page and "About" page]. If Porkbun marks the name as premium, it costs more: stop and tell Claude. GST is not read, and your card may add a foreign currency fee [inference]: check the total at checkout.
7. Know before you pay: the first term is one year, and the price of later years can rise. The agreement says the renewal price "may be higher or lower" and that fees are non-refundable, and Porkbun expects `.com` to rise "about 7% every year from 2026 until 2030" [read: registration agreement and help article 201, 27 Nov 2026].
8. Buy one year. Pay by card: PayPal "can't be used for automatic payments" [read: Porkbun "Payment options" page].
9. Auto renew is on by default [read: Porkbun help, "How to turn off auto renew"]. Keeping it is your choice. On: the domain renews each year at that year's price, and the charge is final. Off: Porkbun emails you about 1 month and 1 week before the end [read: agreement, renewal notification policy]. No page says letting it end is free [not found].
10. Check that WHOIS privacy is on for the domain, so your name and address are not public. Porkbun says it is free and "enabled by default" [read: Porkbun .com page and help article 97].
11. In Domain Management, check the lock icon next to the domain. Green means locked against transfer to another registrar [read: Porkbun help article 27]. Whether a new domain is locked by default is not read. If it is gray, click it to lock it [inference].
12. In the AWS console, open Route 53, choose **"Hosted zones"** [read], then **"Create hosted zone"** [read]. Enter the domain, not the subdomain, keep the type **"Public hosted zone"** [read], and press **"Create"** [read]. It costs USD 0.50 a month [read: Route 53 pricing], paid from credits [inference: price-gate.md section 5].
13. Open the new zone. Under **"Hosted zone details"** [read], note the hosted zone ID and the four names under **"Name servers"** [read]. Do not add or delete any NS or SOA record [read: Route 53 guide, "domain that's in use" page].
14. Add three records that say the domain sends no email (D45). In the zone, press **"Create record"** [read: Route 53 guide, resource-record-sets-creating], leave the name empty (the domain itself [read]), type TXT, value `"v=spf1 -all"` with the double quotes, and press **"Create records"** [read: the same page].
15. The same way: name `_dmarc`, type TXT, value `"v=DMARC1; p=reject"`. It also covers every subdomain [read: RFC 9989].
16. The same way: name empty, type MX, value `0 .` (the domain takes no email [read: RFC 7505]). Route 53 accepted it at T018 (Settled in D46). If it ever refuses, skip this record and tell Claude. If a project ever sends email from the domain, these three records must change first.
17. At Porkbun, open Domain Management, open the domain's **"Details"** [read], and edit **"Nameservers"** [read]. Remove every entry and add the four Route 53 names, one per line. If the page refuses the dot at the end of a name, remove the dot [inference].
18. Press **"Save Nameservers"** [read: Porkbun help, "How to change your nameservers"], and press **"Submit"** [read] if a confirmation appears.
19. Wait. The change can take up to 48 hours to reach every part of the internet [read: the same Porkbun page].
20. On the laptop, check it: `Resolve-DnsName -Name yourdomain.com -Type NS` (with your domain, not the subdomain). The command works on this PC [tested, on another domain]. Every name in the NameHost column should contain `awsdns` [inference]. If Porkbun's own names still show, wait longer.
21. Send Claude the full subdomain (for example `riskfilings.yourdomain.com`) and the hosted zone ID. They hold no secret. They become DomainName (the subdomain) and HostedZoneId in OWNER_STEPS.md step 14.
22. Before the Free plan ends (the date is on the Billing and Cost Management home page [read: free-tier-plans.html]), do the Porkbun steps in TEARDOWN.md: name servers back to Porkbun's own, the check, and auto renew off. Otherwise the domain could be taken over when the zone goes [inference]. If another project uses the domain by then, ask Claude first: its records must move out.
