# Matching rules

A candidate must be open, have an exact normalized origin and destination, fit within the truck's declared capacity, and have a pickup date on the requested local calendar day. Excluded/declined IDs are removed for the rest of the call.

Candidates are ordered by highest listed price, then earliest pickup time, then creation time. Price ranking assumes that a given exact route is priced in one currency; multi-currency conversion is intentionally not attempted. The selected result is read from PostgreSQL and all offer attributes come directly from that row.

Place normalization currently supports Kampala, Gulu, Mbale, Mbarara, Jinja, Lira, Fort Portal, Arua, Mukono, Masaka, Entebbe, Mombasa, Nairobi, Eldoret, Kisumu, Nakuru, Thika, Malaba, Busia, Kigali, Kigoma and Dar es Salaam. New aliases belong in `matching_service.py` with tests.
