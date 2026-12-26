# Power BI report

`MachineHealth.pbip` is a Power BI project: the same thing as a `.pbix`, saved
as text files so that Git can track it. It holds no data until you refresh it.

> These files were written as code. They pass Microsoft's published file
> schemas and the data model loads in Microsoft's own library, but the report
> has not been opened in Power BI Desktop yet.

## Open it

1. Run the pipeline once, so the tables are filled.
2. Open `MachineHealth.pbip` in an up-to-date Power BI Desktop.
3. Click **Refresh**. When it asks how to sign in, choose **Database** and enter
   your PostgreSQL user and password. If it says it cannot use an encrypted
   connection, accept: the database is on your own PC.
4. If your server is not `localhost:5432`, change it under **Transform data >
   Edit parameters**.

After each pipeline run, click **Refresh** to load the new results.

## Pages

| Page | What it shows | View it reads |
| :--- | :--- | :--- |
| Fleet overview | Engines per risk band, and all engines ranked by predicted cycles left | `fleet_overview` |
| Engine detail | One sensor of one engine: readings, z-score flags and the 20-cycle forecast | `engine_detail` |
| Model performance | RMSE per model, and predicted against true cycles left | `latest_metrics`, `latest_predictions` |

## Save the finished version

- **File > Save as** and choose `.pbix` to get the single-file version.
- **File > Export > Export to PDF** for the PDF.
- Save a screenshot of each page in `docs/images/` and add it to the main README.
