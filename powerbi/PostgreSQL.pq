let
    Database = PostgreSQL.Database("localhost:5432", "finzow"),
    Ledger = Database{[Schema="finzow", Item="ledger"]}[Data],
    Source = Table.SelectColumns(Ledger, {"period", "city", "segment", "merchant", "category", "method", "status", "primary_reason", "payment_id", "account_id", "approved", "gross_paise", "refund_paise", "net_paise", "flagged", "duplicate_flag", "spike_flag", "burst_flag"}),
    Typed = Table.TransformColumnTypes(Source, {{"period", type text}, {"city", type text}, {"segment", type text}, {"merchant", type text}, {"category", type text}, {"method", type text}, {"status", type text}, {"primary_reason", type text}, {"payment_id", Int64.Type}, {"account_id", Int64.Type}, {"approved", Int64.Type}, {"gross_paise", Int64.Type}, {"refund_paise", Int64.Type}, {"net_paise", Int64.Type}, {"flagged", Int64.Type}, {"duplicate_flag", Int64.Type}, {"spike_flag", Int64.Type}, {"burst_flag", Int64.Type}})
in
    Typed
