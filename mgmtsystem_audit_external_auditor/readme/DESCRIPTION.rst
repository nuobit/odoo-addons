This module adds a second list, *External Auditors*, to the *Auditors* tab of
an audit. In it, the users who can edit the audit add the auditors who are not
Odoo users, such as the people of a certification body, and remove them.

Behavior:

* The list offers the existing contacts, people or companies, that have no
  active Odoo user. No contact can be created from it.
* Like the list of users, it is read-only once the audit is closed.
* The audit report and the verification list print the external auditors after
  the internal ones, and the calendar of the audits shows them.
* An external auditor who later gets an Odoo user stays in the list.
* The automatic e-mails of an audit go only to Odoo users: the external
  auditors do not receive them.
