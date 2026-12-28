*Product Expiry Removal Required* asks for the removal date of every lot of a
product that uses expiration dates. A generic lot holds units of many real lots,
so any date on it would be made up. With this module a generic lot has no dates,
and its removal date is not asked for.

Behavior:

* Marking a lot as generic empties its expiration, best before, removal and alert
  dates. A generic lot does not take them from the days set on its product either.
* A date written on a generic lot is refused.
* Unmarking a lot asks for its removal date again, if its product uses expiration
  dates.
* Nothing changes for the other lots.
