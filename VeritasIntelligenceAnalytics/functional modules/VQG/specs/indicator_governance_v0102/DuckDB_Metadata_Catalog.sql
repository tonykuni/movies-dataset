-- Metadata only. Run with this package directory as the working directory.
CREATE OR REPLACE VIEW vqg_vdf_raw_input_requests_v0101 AS SELECT * FROM read_parquet('VQG_VDF_Raw_Input_Requests_v0101.parquet');
CREATE OR REPLACE VIEW vqg_indicator_input_map_v0101 AS SELECT * FROM read_parquet('VQG_Indicator_Input_Map_v0101.parquet');
CREATE OR REPLACE VIEW vqg_raw_field_requirements_v0101 AS SELECT * FROM read_parquet('VQG_Raw_Field_Requirements_v0101.parquet');
CREATE OR REPLACE VIEW vqg_definition_catalog_v0102 AS SELECT * FROM read_parquet('VQG_Definition_Catalog_v0102.parquet');
CREATE OR REPLACE VIEW vqg_parameter_definitions_v0102 AS SELECT * FROM read_parquet('VQG_Parameter_Definitions_v0102.parquet');
CREATE OR REPLACE VIEW vqg_calculation_policies_v0102 AS SELECT * FROM read_parquet('VQG_Calculation_Policies_v0102.parquet');
CREATE OR REPLACE VIEW vqg_definition_review_v0102 AS SELECT * FROM read_parquet('VQG_Definition_Review_v0102.parquet');
SELECT count(*) AS raw_input_requests FROM vqg_vdf_raw_input_requests_v0101;
