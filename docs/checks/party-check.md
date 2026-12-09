# Role check of the named suppliers and customers (30 Nov 2026)

The named parties come from DeepSeek V3.2 on Amazon Bedrock (run 20261129_214524, D51). For each filing the model named the suppliers and customers in Item 1A, gave each a role (supplier or customer) and a quote. The quote check proves the quote is in the filing. It does not prove the role. The PR #96 review found a role the quote contradicts: Apple's "Google LLC" was named a supplier, but its quote says Apple earns revenue from Google. So each role was checked (PR #96 review, finding 1). Every verdict and reason is kept in `party-check.jsonl`, one line per party.

## How

- **Which parties:** the 65 of 69 whose quote passed the quote check. The 4 whose quote failed are left out of the pages without a role check: BA 2025 "Airbus" (customer), F 2024 "Unifor" (supplier), WMT 2025 "VIZIO Holding Corp." (supplier) and XOM 2024 "Pioneer" (supplier) [tested: database query, 30 Nov 2026].
- **Who:** one Claude checker, started by the building agent. Claude is a different model family from DeepSeek, so this is not a model checking itself.
- **What it saw:** per party, the name, the role, the quote and about 700 characters of filing text on each side of the quote. The building agent made this packet from the database.
- **The question:** right (the text shows the party has that role toward the filing company), wrong (the text shows another relationship or the opposite role) or unsure (the text does not show enough). Supplier and customer were defined, and the checker was told that a competitor, a company bought or sold, a joint-venture or investment partner, a union, a regulator or a party only in a lawsuit is neither. It was told to judge from the text only.
- **What the pages show:** only the parties marked right, with their quote. Each company page also gets the number of parties left out.

## Result [tested: the 65 lines of `party-check.jsonl`, counted by script]

**23 of 65 roles confirmed.** 27 wrong, 15 unsure. With the 4 failed quotes, 46 of the 69 named parties are left out of the pages.

This is a negative result. The model often named a company that a risk factor mentions, for a reason other than supply: unions (Boeing), companies bought (Spirit, Hess, Activision Blizzard), lawsuit opponents (Epic Games), investment partners (Brookfield, Apollo, OpenAI). The prompt asked for suppliers and customers, and the reply rules check only that the name is in its quote. The confirmed 23 come from 7 companies: AMD, F, INTC, LMT, NVDA, TSLA and WMT.

Author's note (the building agent, not the checker): LMT 2024 "Taiwan" is marked right, but the quote says the sales are "foreign military sales by the U.S. Government to Taiwan". So the direct customer is the U.S. Government, and Taiwan is the end buyer. The owner kept Taiwan, with a note that the direct seller to Taiwan is the U.S. Government (30 Nov 2026, `config/party_notes.json`). The page shows the note next to the party.

## Every verdict

The checker's words, as written in `party-check.jsonl`.

| Filing | Name | Role given by the model | Verdict | Reason |
|---|---|---|---|---|
| AAPL 2025 | Google LLC | supplier | wrong | Apple earns revenue from Google under licensing deals to offer Google search on Apple platforms, so money flows from Google to Apple, not a supply to Apple. |
| AAPL 2026 | Google LLC | supplier | wrong | Apple earns revenue from Google under licensing deals to offer Google search on Apple platforms, so money flows from Google to Apple, not a supply to Apple. |
| AMD 2025 | Tongfu Microelectronics Co., Ltd. | supplier | wrong | Tongfu affiliates are AMD's joint venture partners, and the ATMP services come from the joint ventures, not from Tongfu. |
| BA 2024 | IAM 751 | supplier | wrong | IAM 751 is a union that represents Boeing employees and held a strike, not a supplier. |
| BA 2024 | Spirit AeroSystems Holdings, Inc. (Spirit) | supplier | wrong | The quote is about Boeing's pending acquisition of Spirit, which makes Spirit an acquisition target here, not a supplier. |
| BA 2025 | Spirit | supplier | wrong | The quote is about Boeing's acquisition of Spirit, which makes Spirit an acquired company here, not a supplier. |
| BA 2025 | International Association of Machinists and Aerospace Workers (IAM) District 751 | supplier | wrong | IAM District 751 is a union that represents Boeing employees and went on strike, not a supplier. |
| BA 2025 | IAM District 837 | supplier | wrong | IAM District 837 is a union that represents Boeing employees and went on strike, not a supplier. |
| BA 2025 | Society of Professional Engineering Employees in Aerospace | supplier | wrong | This is a union with contracts covering Boeing employees, not a supplier. |
| CVX 2024 | Hess Corporation | supplier | wrong | The quote is about Chevron's planned acquisition of Hess, which makes Hess an acquisition target, not a supplier. |
| CVX 2024 | Exxon Mobil Corporation | supplier | wrong | Exxon affiliates are parties to the Stabroek operating agreement and arbitration with a Hess subsidiary, not a supplier to Chevron. |
| CVX 2024 | China National Offshore Oil Corporation | supplier | wrong | CNOOC is a party to the Stabroek operating agreement and arbitration with a Hess subsidiary, not a supplier to Chevron. |
| CVX 2025 | Hess | supplier | wrong | The quote is about Chevron's completed acquisition of Hess, which makes Hess an acquired company, not a supplier. |
| F 2025 | BlueOval SK, LLC | supplier | wrong | The quote describes Ford's investment in BlueOval SK and its planned disposal, which is an investment or venture, not a supply relationship. |
| GOOGL 2024 | Epic Games | customer | wrong | Epic Games appears only as the opposing party in the Epic Games v. Google antitrust lawsuit. |
| INTC 2024 | SK hynix | customer | wrong | Intel agreed to sell its NAND memory business to SK hynix, which is a divestiture of a business, not a customer buying products. |
| INTC 2025 | Brookfield | supplier | wrong | Brookfield is a joint investment and financing partner (SCIP) for the Arizona expansion, not a supplier. |
| INTC 2025 | Apollo | supplier | wrong | Apollo is a joint investment and financing partner (SCIP) for Fab 34 in Ireland, not a supplier. |
| MSFT 2025 | Activision Blizzard, Inc. | supplier | wrong | The quote says Microsoft completed its acquisition of Activision Blizzard, which makes it an acquired company, not a supplier. |
| MSFT 2026 | Activision Blizzard, Inc. | supplier | wrong | The quote says Microsoft completed its acquisition of Activision Blizzard, which makes it an acquired company, not a supplier. |
| MSFT 2026 | OpenAI | supplier | wrong | The text shows only a long-term strategic partnership, listed with acquisitions and alliances, not a supply relationship. |
| NVDA 2026 | OpenAI | supplier | wrong | NVIDIA is finalizing an investment and partnership agreement with OpenAI, which is an investment, not a supply relationship. |
| PG 2025 | Coty | customer | wrong | Coty was the counterparty in P&G's 2017 Beauty Brands divestiture, mentioned for tax treatment, not a customer buying products. |
| WMT 2025 | ONE | supplier | wrong | ONE is described as Walmart's fintech venture, a strategic alliance, not a supplier. |
| WMT 2025 | Flipkart | supplier | wrong | The text calls Flipkart Walmart's subsidiary, named in antitrust matters in India, not a supplier. |
| WMT 2025 | Wal-Mart de México, S.A.B. de C.V. | supplier | wrong | Walmex appears as the subject of a Mexican competition proceeding within Walmart's own operations, not as a supplier. |
| XOM 2024 | OPEC or OPEC+ | supplier | wrong | OPEC sets production quotas that affect world supply, and the text does not show it selling anything to Exxon. |
| AMD 2024 | Sony | customer | unsure | The text ties semi-custom SoC success to the success of Sony consoles, but it does not say Sony buys AMD products. |
| AMD 2025 | Microsoft Corporation | supplier | unsure | The text says AMD needs Microsoft's software support for its products, which is ecosystem support, and does not say Microsoft sells anything to AMD. |
| AMD 2025 | Sony | customer | unsure | The text ties semi-custom SoC success to the success of Sony consoles, but it does not say Sony buys AMD products. |
| AMD 2025 | Microsoft | customer | unsure | The text ties semi-custom SoC success to the success of Microsoft consoles, but it does not say Microsoft buys AMD products. |
| BA 2024 | Spirit | supplier | unsure | The text says the FAA investigation of the 737 quality system included Spirit, but it does not say Spirit supplies Boeing. |
| BA 2024 | Alaska Airlines | customer | unsure | The text names the Alaska Airlines 737-9 accident only, and does not say Alaska Airlines bought aircraft from Boeing. |
| BA 2024 | China | customer | unsure | The text says Boeing has Chinese customers and orders from China, but China is named as a market, not as a buyer. |
| F 2024 | BlueOval SK | supplier | unsure | The text names BlueOval SK facilities as domestic battery makers that gain tax credits, but does not say BlueOval SK supplies Ford. |
| INTC 2024 | SolarWinds Corporation | supplier | unsure | The SolarWinds compromise is given as an example of supply chain attacks, but the text does not say Intel bought or used SolarWinds software. |
| LMT 2024 | Türkish Utility Helicopter Program (TUHP) | customer | unsure | Lockheed has contracts supporting TUHP, but TUHP is a program, and the text does not name who buys under those contracts. |
| LMT 2025 | Türkish Utility Helicopter Program (TUHP) | customer | unsure | Lockheed has contracts supporting TUHP, but TUHP is a program, and the text does not name who buys under those contracts. |
| MSFT 2025 | OpenAI | supplier | unsure | OpenAI is called a strategic partner that may develop AI used in Microsoft offerings, but the text does not say OpenAI sells to Microsoft. |
| NVDA 2025 | Microsoft | customer | unsure | The text mentions an agreement with Microsoft for the Xbox that gives stock purchase rights, but does not say Microsoft buys NVIDIA products. |
| NVDA 2026 | Microsoft | customer | unsure | The text mentions an agreement with Microsoft for the Xbox that gives stock purchase rights, but does not say Microsoft buys NVIDIA products. |
| WMT 2025 | Branch Messenger, Inc. | supplier | unsure | Branch is a co-defendant in a CFPB lawsuit and offered a payment product used for drivers, but the text does not clearly say it sells to Walmart. |
| AMD 2024 | Taiwan Semiconductor Manufacturing Company Limited (TSMC) | supplier | right | AMD says it relies on TSMC to produce all wafers at 7 nm or smaller, as a third-party wafer foundry. |
| AMD 2024 | GLOBALFOUNDRIES Inc. (GF) | supplier | right | AMD says it relies primarily on GF for wafers at process nodes larger than 7 nm, as a third-party wafer foundry. |
| AMD 2025 | Taiwan Semiconductor Manufacturing Company Limited (TSMC) | supplier | right | AMD says it relies on TSMC to produce all wafers at 7 nm or smaller, as a third-party wafer foundry. |
| AMD 2025 | GLOBALFOUNDRIES Inc. (GF) | supplier | right | AMD says it relies primarily on GF for wafers at process nodes larger than 7 nm, as a third-party wafer foundry. |
| F 2024 | Takata | supplier | right | About 3.5 million Takata airbag inflators are in Ford vehicles, and the text discusses defective components received from suppliers. |
| F 2024 | ARC Automotive | supplier | right | Ford has 2.5 million vehicles containing inflators from ARC Automotive, components the text treats as received from suppliers. |
| F 2024 | Delphi Automotive | supplier | right | Ford has 2.5 million vehicles containing inflators from Delphi Automotive, components the text treats as received from suppliers. |
| F 2025 | Takata | supplier | right | About 3.5 million Takata airbag inflators are in Ford vehicles, and the text discusses defective components received from suppliers. |
| F 2025 | ARC Automotive | supplier | right | Ford has 2.5 million vehicles containing inflators from ARC Automotive, components the text treats as received from suppliers. |
| F 2025 | Delphi Automotive | supplier | right | Ford has 2.5 million vehicles containing inflators from Delphi Automotive, components the text treats as received from suppliers. |
| INTC 2024 | ASML Holding N.V. (ASML) | supplier | right | Intel says ASML is currently the sole supplier of the EUV lithography tools it deploys. |
| INTC 2025 | ASML Holding N.V. (ASML) | supplier | right | Intel says ASML is currently the sole supplier of the EUV lithography tools it deploys. |
| LMT 2024 | Taiwan | customer | right | The text describes foreign military sales to Taiwan involving Lockheed Martin products and refers to sales to Taiwan. |
| NVDA 2025 | Micron | supplier | right | The text calls Micron a supplier of NVIDIA. |
| NVDA 2026 | Groq, Inc. | supplier | right | NVIDIA licenses intellectual property from Groq and made significant nonrefundable payments for it. |
| TSLA 2024 | Panasonic | supplier | right | Tesla says it relies on suppliers such as Panasonic for lithium-ion battery cells. |
| TSLA 2024 | Contemporary Amperex Technology Co. Limited (CATL) | supplier | right | Tesla says it relies on suppliers such as CATL for lithium-ion battery cells. |
| TSLA 2025 | Panasonic | supplier | right | Tesla says it relies on suppliers such as Panasonic for lithium-ion battery cells. |
| TSLA 2025 | Contemporary Amperex Technology Co. Limited (CATL) | supplier | right | Tesla says it relies on suppliers such as CATL for lithium-ion battery cells. |
| WMT 2025 | Visa | supplier | right | Walmart has contracts with payment card networks such as Visa to accept and process card payments, a service relationship. |
| WMT 2025 | Mastercard | supplier | right | Walmart has contracts with payment card networks such as Mastercard to accept and process card payments, a service relationship. |
| WMT 2025 | American Express | supplier | right | Walmart has contracts with payment card networks such as American Express to accept and process card payments, a service relationship. |
| WMT 2025 | Discover | supplier | right | Walmart has contracts with payment card networks such as Discover to accept and process card payments, a service relationship. |

## Limits

- One checker, not several. It saw about 700 characters on each side of the quote, not the whole filing.
- A role marked unsure may be true in fact (for example, Sony buys AMD's console chips), but the quoted text does not show it, and the page shows only what a quote supports.
- Parties come from Item 1A only (research R3). Suppliers named only in Item 1 or the notes are missed.
