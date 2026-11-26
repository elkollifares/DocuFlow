# Configure and deploy the native UiPath workflow

These steps must be completed manually in UiPath Automation Cloud. They have **not** been
executed against a tenant from this repository.

## 1. Provision Automation Cloud

1. Enable Document Understanding, Orchestrator, Action Center, and Studio Web for the tenant.
2. In Document Understanding, create a modern project and document types for invoice,
   receipt, and the target PDF forms. Define the six canonical fields: `invoice_number`,
   `date`, `customer_name`, `amount`, `tax`, and `currency` (omit invoice number only where
   the form truly does not contain one).
3. Upload/train representative documents, publish a version, assign `Staging`, test it,
   then assign `Production` only after acceptance.
4. For IXP, create and publish the Unstructured and Complex Documents model. Record its
   document type ID and Production tag. Studio Web's **Extract Document Data** supports IXP
   models; choose the IXP project/model in that activity.
5. In Orchestrator, create a folder, a storage bucket, and an Action Center catalog. Grant
   the automation user the required folder access. The wait activity documentation requires
   Actions `View`, Storage Files `View`/`Delete` when removal is enabled, and Storage Buckets
   `View`.

## 2. Create the Studio Web project

1. Open Studio Web and create an RPA workflow with **Cross-platform** compatibility.
2. Add an input named `document` of type `File`.
3. Reproduce [`workflows/DocuFlow-IDP.workflow.yaml`](../workflows/DocuFlow-IDP.workflow.yaml).
   Search the activity panel for these exact documented activity names:
   **Classify Document**, **Create Classification Validation Task**,
   **Wait for Classification Validation Task and Resume**, **Extract Document Data**,
   **Create Validation Task**, and **Wait for Validation Task and Resume**.
4. In **Classify Document**, set Input to `document`, select the DU project and Production
   version/tag, set Minimum confidence to `65`, and store output as `classified_data`.
5. If the document type is unknown or confidence is below policy, create and wait for a
   classification validation task. Select the folder, bucket, and catalog created above.
6. In **Extract Document Data**, pass the resulting Document Data—not the original file—to
   avoid a second digitization charge. Select the extraction project/version and choose
   **Use Classification Result** where the project has an unambiguous mapped extractor.
   For IXP, select the published IXP model. Set **Generate data type** to `False` if the
   generic DictionaryData contract is needed by the downstream mapper.
7. Evaluate the four required fields and their Extraction Confidence Score. If any value is
   absent or below `80`, use **Create Validation Task**, then **Wait for Validation Task and
   Resume**. Set Extracted fields validation confidence % to `80`.
8. Map the validated Document Data into the JSON contract shown in `docs/api.md`. Send it to
   `POST /v1/documents/import` through your organization-approved HTTP connection, or write
   JSON/CSV to approved cloud storage. Do not embed a client secret in the workflow.

## 3. Test and publish

1. Run each synthetic PDF from `samples/input/` and at least one scanned image-only PDF.
2. Force a low-confidence value and verify that Action Center receives, renders, and resumes
   both classification and extraction tasks.
3. Verify duplicate behavior at the intake layer and error routing with a corrupt PDF.
4. Compare validated values with expected values; record accuracy and processing time.
5. Publish the workflow, create an unattended process in the target folder, and supply the
   input file through the chosen trigger/intake mechanism.
6. Promote only the same tested package and model version/tag from development to test and
   production. Use separate folders, buckets, credentials, and Action Center catalogs.

## 4. Configure backend OAuth access

1. In **Admin > External Applications**, add a confidential application using application
   scopes/client credentials.
2. Grant only the DU scopes required by the selected calls:
   `Du.Digitization.Api`, `Du.Classification.Api`, `Du.Extraction.Api`, and, only if using
   the API validation path, `Du.Validation.Api`.
3. Assign the external app to the required folder where applicable. Copy the App ID and
   secret once into the deployment secret store.
4. Run the DU Framework Discovery API (or use its Swagger UI from Document Understanding)
   and set project, classifier, tag, and document type IDs from the actual response. Never
   guess IDs.

## Official references

- [OAuth client credentials and token URL](https://docs.uipath.com/automation-cloud/automation-cloud/latest/api-guide/getting-started-with-external-apis)
- [Document Understanding API overview](https://docs.uipath.com/document-understanding/automation-cloud/latest/api-guide/api-overview)
- [DU Discovery API](https://docs.uipath.com/document-understanding/automation-cloud/latest/api-guide/use-the-discovery-service)
- [Digitization API](https://docs.uipath.com/document-understanding/automation-cloud/latest/api-guide/use-the-digitization-service)
- [IXP through the DU API](https://docs.uipath.com/ixp/automation-cloud/latest/flow-user-guide/consuming-models-via-du-api)
- [Classify Document activity](https://docs.uipath.com/activities/other/latest/document-understanding/document-understanding-classify-document)
- [Extract Document Data activity](https://docs.uipath.com/activities/other/latest/document-understanding/extract-document-data)
- [Create Validation Task activity](https://docs.uipath.com/activities/other/latest/document-understanding/document-understanding-create-document-validation-action)
- [Wait for Validation Task and Resume](https://docs.uipath.com/activities/other/latest/document-understanding/wait-for-document-validation-task-and-resume)
