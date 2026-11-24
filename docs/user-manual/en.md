---
title: Inventory Management — User Manual
subtitle: For owners, managers, warehouse staff and viewers
lang: en
dir: ltr
---

# About this manual

Inventory Management keeps track of what your business has in each warehouse, what you buy from suppliers, what you sell to customers and what you move between warehouses. Every change in stock is recorded with who made it and when, and stock can never go below zero.

This manual explains every screen and workflow step by step. The chapter *Guided walkthrough with the grocery sample data* is a hands-on exercise with ready-made sample data (a grocery chain), which is the fastest way to learn.

The interface works in **Persian** and **English**. Button names in this manual are written exactly as they appear in the English interface.

# Getting started

## Opening the application

Open the address your administrator gave you in a modern browser (Chrome, Firefox, Edge or Safari). On a local installation this is **http://localhost:8080**.

![The login page](images/en/login.png){width=80%}

## Creating an account and logging in

1. If you have no account, click **No account? Register**, enter your full name, email and a password (at least 8 characters, not only digits, not too common) and register.
2. Log in with your email and password.
3. Forgot your password? Click **Forgot your password?** on the login page and enter your email; a link to set a new password is sent to it.

## Choosing the language

The language selector is at the top of every page, including the login page. Switching takes effect immediately, without reloading:

- **Persian** turns the whole page right to left, shows Persian digits and uses the Solar Hijri calendar for dates.
- **English** uses left-to-right layout and the Gregorian calendar.

Your choice is saved in your profile and applied automatically the next time you log in, on any device.

## Your first organization

All data belongs to an *organization* (a company or a shop chain). After the first login:

- If a colleague already added you to an organization, it opens directly.
- Otherwise you are asked to **Create organization**. Enter its name; you become its **Owner** and can then add colleagues (see *Administration*).

If you belong to several organizations, switch between them with the selector at the top left. Data of one organization is never visible in another.

## The guided tour

The first time you open the dashboard, a short tour starts by itself. It highlights each part of the screen and explains it in a few words; it never clicks anything or changes data.

![The tour starts with a welcome card](images/en/tour-welcome.png){width=100%}

- **Next** and **Back** move through the steps; *Step x of n* shows where you are.
- **Skip tour** or the **Esc** key closes it at any time.
- The tour only shows what your role can use: a viewer, for example, does not see the steps about the audit log or members.
- Start it again whenever you like with the **Tour** button at the top of the page.

![A tour step highlighting the language selector](images/en/tour-language.png){width=100%}

# Roles and permissions

Every member of an organization has one role. The interface shows only the buttons your role may use, and the server checks every action again.

| Role | What the role can do |
|---|---|
| **Owner** | Everything, including adding or removing other owners. An organization always keeps at least one owner. |
| **Admin** | Everything except managing owners: members, warehouses, audit log, plus all manager tasks. |
| **Manager** | Products, categories, units, suppliers, customers, stock adjustments; approves and rejects purchases, confirms sales, cancels documents; sees reports. |
| **Operator** | Day-to-day warehouse work: creates purchase, sales and transfer documents, submits purchases, receives goods, dispatches sales, ships and receives transfers. No reports. |
| **Viewer** | Read only: sees all lists, details and reports, changes nothing. |

| Task | Owner | Admin | Manager | Operator | Viewer |
|---|:-:|:-:|:-:|:-:|:-:|
| See stock, documents, history | ✓ | ✓ | ✓ | ✓ | ✓ |
| Create and edit draft documents | ✓ | ✓ | ✓ | ✓ | |
| Receive, dispatch, ship goods | ✓ | ✓ | ✓ | ✓ | |
| Approve purchases, confirm sales, cancel | ✓ | ✓ | ✓ | | |
| Products, suppliers, customers, adjustments | ✓ | ✓ | ✓ | | |
| Reports and Excel exports | ✓ | ✓ | ✓ | | ✓ |
| Warehouses, members, audit log | ✓ | ✓ | | | |

# The main screen

![The dashboard](images/en/dashboard.png){width=100%}

- **Sidebar** (left in English, right in Persian): the sections of the application. The red number next to *Low stock* is the number of products below their minimum.
- **Top bar**: organization selector, **Tour**, the notification bell, the language selector, your name (opens your profile) and **Log out**.
- **Lists** have a search box and filters at the top and *Previous* / *Next* page buttons at the bottom. Click a row or its number to open the details.

# Dashboard

The dashboard shows the most important numbers of the selected organization:

- **Total inventory value**: quantity × purchase price over all warehouses (only for roles that see reports).
- **Low-stock products**: how many products are below their minimum.
- **Purchases awaiting approval**, **Purchases awaiting receipt** and **Sales awaiting dispatch**: work waiting for you.
- **Recent stock movements**: the last changes in stock.

Click a card to open the list behind it. The numbers are refreshed at most once a minute.

# Base data: warehouses, products, suppliers and customers

Set these up once before working with documents. Managers and above edit products, categories, units, suppliers and customers; owners and admins edit warehouses.

## Warehouses

**Warehouses → New warehouse**: a name, a short code (e.g. *WH-CEN*), an address and optionally a responsible member. Stock is always kept per warehouse.

## Categories and units

- **Categories** form a tree: a category can have a **Parent category** (e.g. *Dairy* under *Fresh food*).
- **Units of measurement** have a name and a symbol, e.g. *Kilogram / kg*, *Piece / pc*, *Pack*. A unit that is already used by a product cannot be deleted.

## Products

![The product list](images/en/products.png){width=100%}

**Products → New product**:

| Field | Meaning |
|---|---|
| Product name | As it should appear on documents. |
| SKU | Your internal code, unique within the organization (e.g. *VEG-001*). |
| Barcode | Optional; also unique when given. |
| Category, Unit of measurement | Chosen from the lists above. |
| Purchase price, Selling price | Proposed automatically on new purchase and sales orders. |
| Minimum stock | When the total stock falls below this, the product appears under *Low stock* and a notification is sent. |

**Goods sold by weight**: choose a unit such as *kg*; quantities can have up to three decimals (e.g. 2.750 kg). For goods counted in pieces or packs, use whole numbers.

## Importing products from a file

**Products → Import from file** accepts a CSV file (UTF-8, comma-separated) with this header row:

```text
name,sku,barcode,category,unit,purchase_price,selling_price,minimum_stock
```

Only *name*, *sku* and *unit* are required; *category* and *unit* are matched by name. The file is processed in the background. When it finishes you see how many products were created and, for each rejected row, the row number and the problem. A row whose SKU already exists, or appears twice in the file, is rejected; the other rows are still imported.

## Suppliers and customers

**Suppliers** and **Customers** each have a name, phone, email and address. They are chosen on purchase and sales orders.

## Deactivating instead of deleting

Products, categories, warehouses, suppliers and customers are **deactivated**, not deleted, so old documents and history stay complete. Inactive records disappear from selection lists but remain visible in old documents. Use **Activate** to bring one back.

# Inventory

## Stock per warehouse and totals

![Inventory](images/en/inventory.png){width=100%}

**Inventory** has two views:

- **Stock per warehouse**: one row per product and warehouse.
- **Totals per product**: the total over all warehouses, with the minimum stock beside it.

Filter by warehouse, category or text (name, SKU, barcode).

## Stock adjustment

Use **Stock adjustment** (managers and above) when the real stock differs from the system: after counting, damage or loss. Choose the product, the warehouse, **Increase** or **Decrease**, the quantity, a **Reason** (*Initial stock, Count correction, Damage, Loss, Other*) and a note.

A decrease larger than the stock in that warehouse is refused. The adjustment is recorded once even if you press *Save* twice after a network problem.

## Low stock

![Low stock](images/en/low-stock.png){width=100%}

**Low stock** lists active products whose **total over all warehouses** is below their minimum stock, with the shortfall. Owners, admins and managers also get a notification the moment a product drops below its minimum, and a daily summary every morning at 07:00 UTC (10:30 Tehran time) while anything is still low.

## Stock movements

**Stock movements** is the complete, unchangeable history of stock: every row shows the date, type (*Initial stock, Stock adjustment, Purchase receipt, Sale dispatch, Transfer out, Transfer in, Transfer return*), product, warehouse, the change (+ or −), the **Balance after** the movement, the user and the document it came from. Filter by product, warehouse, type and date range.

Mistakes are never edited away: they are corrected with a new adjustment, so the history always explains the current stock.

# Purchase orders

A purchase order changes stock **only when goods are received**. Creating, submitting and approving change nothing in the warehouse.

![Purchase orders](images/en/purchases.png){width=100%}

| Step | Who | Button | Status after |
|---|---|---|---|
| 1. Create | Operator and above | **New purchase order** | Draft |
| 2. Submit | Operator and above | **Submit for approval** | Submitted |
| 3. Decide | Manager and above | **Approve** or **Reject** | Approved / Rejected |
| 4. Receive | Operator and above | **Receive goods** | Partially received / Received |
| Cancel | Manager and above | **Cancel order** | Cancelled |

1. **Create**: choose the **Supplier** and the **Receiving warehouse**, then **Add line** for each product with quantity and unit price (proposed from the product's purchase price). Each product may appear once. The order gets a number such as *PO-000006*. Only drafts can be edited.
2. **Submit for approval** sends it to the managers.
3. **Approve** or **Reject**. The approver and the time are recorded.
4. **Receive goods** when the delivery arrives. The dialog proposes the outstanding quantities; lower any line that arrived only partly (e.g. 60.250 of 100 kg). Stock in the receiving warehouse increases at once.
    - Something is still outstanding → **Partially received**; receive again when the rest arrives.
    - Everything has arrived → **Received**.
5. **Cancel order** is possible while Draft, Submitted or Approved. Once goods were received the order can no longer be cancelled; return goods with a stock adjustment.

![A partially received purchase order](images/en/purchase-detail.png){width=100%}

The order page shows each line with **Ordered**, **Received** and **Outstanding**, and under **Receipts** every delivery with time and user. Receiving more than is outstanding is refused. If somebody else changed the order in the meantime you see *This action is not allowed in the current status* and the page shows the latest state.

# Sales orders

Stock leaves the warehouse **only at dispatch**, and never more than is there.

| Step | Who | Button | Status after |
|---|---|---|---|
| 1. Create | Operator and above | **New sales order** | Draft |
| 2. Confirm | Manager and above | **Confirm order** | Confirmed |
| 3. Dispatch | Operator and above | **Dispatch goods** | Dispatched |
| Cancel | Manager and above | **Cancel order** | Cancelled |

1. **Create**: choose the **Customer** and the **Dispatch warehouse**, then add lines. Each line shows *In stock in this warehouse*. The unit price comes from the product's selling price and stays fixed on the order.
2. **Confirm order** checks every line against the warehouse. If anything is short, nothing changes and a table lists each product with **Available** and **Requested**. Confirming does not reserve stock.
3. **Dispatch goods** when the goods leave. Stock decreases for all lines together. If another sale used the stock in the meantime, dispatch is refused with the same shortage table and the order stays Confirmed.
4. **Cancel order** while Draft or Confirmed. A dispatched order cannot be cancelled.

![A confirmed sales order, ready to dispatch](images/en/sales-detail.png){width=100%}

Two people pressing *Dispatch goods* at the same moment cannot dispatch twice: one succeeds, the other is told the status changed.

# Warehouse transfers

A transfer moves goods in two steps; while goods are on the road they are counted in neither warehouse.

| Step | Who | Button | Status after |
|---|---|---|---|
| 1. Create | Operator and above | **New transfer** | Draft |
| 2. Ship | Operator and above | **Ship from source** | In transit |
| 3. Receive | Operator and above | **Receive at destination** | Received |
| Cancel | Manager and above | **Cancel transfer** | Cancelled |

1. **Create**: choose the **Source warehouse** and the **Destination warehouse** (they must differ), add products and quantities. Each line shows the stock in the source.
2. **Ship from source** when the truck leaves: stock leaves the source (*Transfer out*). Shipping more than the source holds is refused.
3. **Receive at destination** when it arrives: stock enters the destination (*Transfer in*).
4. **Cancel transfer**: a draft is simply cancelled; an in-transit transfer brings the goods back to the source (*Transfer return*). A received transfer cannot be cancelled: make a transfer in the opposite direction instead.

![A transfer in transit](images/en/transfer-detail.png){width=100%}

# Reports and Excel export

**Reports** is available to owners, admins, managers and viewers.

![Reports](images/en/reports.png){width=100%}

| Tab | Shows | Filters |
|---|---|---|
| Inventory valuation | Each product's quantity × purchase price, and the total value | Warehouse |
| Stock movements | In, out and net per product over a period | Date range, warehouse |
| Purchases | Totals by supplier and the most purchased products | Date range |
| Sales | Totals by customer and the most sold products | Date range |

**Export to Excel** builds the file in the background with the filters you set. The button shows *Building the file...*, then a **Download** link appears and the bell shows a notification. You can keep working meanwhile.

# Notifications

The bell in the top bar shows the number of unread notifications. Click it to see them; **Mark all as read** clears the number.

| Notification | Sent to | When |
|---|---|---|
| A product is below its minimum stock | Owners, admins, managers | The moment stock drops below the minimum |
| Daily low-stock summary | Owners, admins, managers | Every morning at 07:00 UTC, if anything is low |
| Excel file is ready | The person who asked for it | When the export is finished |

# Administration

## Members

![Organization members](images/en/members.png){width=100%}

Owners and admins open **Members**:

- **Add member**: the email of a person who already has an account, and a role. Ask them to register first if needed.
- **Change a role** with the role selector in the member's row. Only an owner can make someone an owner or change another owner.
- **Delete** in a member's row removes them: they lose access at once, and their past actions stay in the history.
- **Leave organization** (in your own row): any member can leave. The last owner cannot leave or be removed.

## Audit log

![Audit log](images/en/audit.png){width=100%}

Owners and admins see the **Audit log**: every important action, newest first, with the time, user, action and record. Filter by action, user or date. Open a row to see the **Before** and **After** values side by side. Nobody can edit or delete the audit log.

## Your profile and password

Click your name in the top bar:

- **Profile**: change your full name and preferred language.
- **Change password**: enter the current password and the new one twice.
- **Log out** ends the session on this device.

# Guided walkthrough with the grocery sample data

The sample organization *«فروشگاه‌های زنجیره‌ای سبزینه»* (a grocery chain) has three warehouses (central warehouse WH-CEN and the Vanak and Tajrish branches), 33 products sold by weight or by count, and documents in every status. Your administrator loads it with:

```bash
docker compose exec backend python manage.py seed_grocery
```

All users have the password `Grocery-Pass-2026`: `owner@`, `manager@`, `operator@` and `viewer@sabzineh.example`. Product and customer names are Persian; switch to Persian for the full experience. Document numbers below are those of a freshly loaded data set.

**A. Look around (as manager@sabzineh.example)**

1. On the **Dashboard**, note the low-stock count and the work waiting.
2. **Low stock** lists at least bananas (FRU-003), minced beef (MEA-003) and saffron (SPC-002).
3. **Inventory**, warehouse *Vanak branch* (WH-VNK): tomatoes (VEG-001) show **14.500 kg** = 30.500 transferred in − 12.250 sold − 3.750 written off as damaged. **Stock movements** for VEG-001 shows these three lines.

**B. Finish a purchase**

4. **Purchase orders → PO-000004** (meat supplier, *Submitted*): **Approve**.
5. Log in as `operator@sabzineh.example`, open PO-000004 and **Receive goods**, accepting all quantities. It becomes *Received* and MEA-003 leaves the low-stock list.
6. Open **PO-000002** (*Partially received*): the *Outstanding* column shows what is still due. Receive the rest.

**C. Finish a transfer**

7. **Transfers → TR-000003** (central → Vanak, *In transit*): **Receive at destination**. Check the Vanak stock.

**D. A sale and a shortage**

8. **Sales orders → SO-000004** (hotel, *Confirmed*): **Dispatch goods**.
9. Create a **New sales order** from the Tajrish branch with a quantity far above *In stock in this warehouse* and save it.
10. As manager, try **Confirm order**: the shortage table shows *Available* and *Requested*. Lower the quantity and confirm again.

**E. Permissions and history**

11. Log in as `viewer@sabzineh.example`: every page opens, but there are no buttons that change data.
12. Log in as `owner@sabzineh.example` and open the **Audit log**: your approvals, receipts and dispatches are at the top.
13. **Reports → Inventory valuation → Export to Excel**, then **Download**.

To start over, the administrator resets the database and loads the sample data again; this deletes **all** data.

# Tips and troubleshooting

## Numbers and dates

- Quantities accept up to three decimals; use them for weighed goods.
- Persian (۱۲۳) and Arabic (١٢٣) digits are accepted in every number field.
- In Persian, dates are entered as Solar Hijri dates such as 1405/08/23.

## Common messages

| Message | Meaning | What to do |
|---|---|---|
| You do not have access to this section. | Your role does not allow it | Ask an owner or admin |
| This action is not allowed in the current status. | The document changed or already moved on | Look at its new status |
| Not enough stock. (with a table) | Not enough in that warehouse | Lower the quantity, transfer or receive stock first |
| This value is already in use. | A unique field such as SKU or code is taken | Choose another value |
| Too many requests. Try again shortly. | Rate limit | Wait a minute |
| Could not reach the server. | The server is not reachable | See below |
| Back on the login page | The session expired | Log in again; saved work is not lost |

## When something does not work

- **The page does not open**: the application is not running. On a local installation run `docker compose up -d` in the project folder and wait about 20 seconds.
- **The page looks outdated after an update**: reload with Ctrl+Shift+R.
- **The Excel export stays at *Building the file...***: the background worker is stopped; the administrator restarts it with `docker compose restart worker`.
- **No organization after login**: you are not a member of any; ask an owner to add you or create your own.
