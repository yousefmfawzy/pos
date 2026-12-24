# Known issues

- `kitchen` and `delivery` have no models or endpoints of their own.
- A customer return is taken from one order line, so a quantity spread over two lines needs two requests.
- Lists have no pagination.
- `manager` has no tests of its own.
- Lines of a saved invoice or purchase order cannot be edited.
- A product edit that sends `current_stock` sets it, also when a sale changed the stock after the form was loaded.
  Send only the fields that changed.
- Order and customer invoice lines from before prices were stored hold the product price at the time of the migration.
  The tax of such an invoice cannot be changed when its lines do not add up to its subtotal.
- Orders that were cancelled before cancelling returned the stock were not corrected.
- Creating a tenant calls the DNS provider when an API key is set, and a DNS failure is only logged.
- With a Cloudflare key, creating a tenant does not create its DNS record: the Cloudflare class does not accept
  the `domain_type` argument that its callers send. The Hostinger class does.

Please report security or data-integrity issues privately to the maintainer rather than in a public issue.
