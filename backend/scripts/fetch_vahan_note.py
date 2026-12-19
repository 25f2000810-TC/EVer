import csv
import io

def main():
    print("Export state-wise EV registration counts manually from the official VAHAN dashboard/data export. Do not scrape the site.")
    print("Record the publication/export date and source URL. No data is fetched by this command.")
    print("CSV template:")
    print("state,vehicle_category,registration_count,published_on,source_url,source_name,retrieved_on")
    print("# Madhya Pradesh|Maharashtra,category exactly as source,count,ISO date,official URL,VAHAN,ISO timestamp")

if __name__ == "__main__": main()
