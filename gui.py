import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox
import threading
import os
import pandas as pd
import time
import matching
import import_requests

class MovieSearchApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Movie Quote Search Engine")
        self.root.geometry("640x480")
        self.tabControl = ttk.Notebook(root)
        self.tab1 = ttk.Frame(self.tabControl)
        self.tab2 = ttk.Frame(self.tabControl)
        self.tabControl.add(self.tab1, text='Search Quotes')
        self.tabControl.add(self.tab2, text='Scrape Scripts')
        self.tabControl.pack(expand=1, fill="both")
        self.setup_search_tab()
        self.setup_scrape_tab()

    def setup_search_tab(self):
        lbl_instruct = ttk.Label(self.tab1, text="Enter a movie quote:", font=("Arial", 12))
        lbl_instruct.pack(pady=10)
        self.search_entry = ttk.Entry(self.tab1, width=60, font=("Arial", 11))
        self.search_entry.pack(pady=5)
        self.search_entry.bind('<Return>', lambda event: self.perform_search())
        btn_search = ttk.Button(self.tab1, text="Search", command=self.perform_search)
        btn_search.pack(pady=10)
        self.results_text = scrolledtext.ScrolledText(self.tab1, width=90, height=20, font=("Arial", 10))
        self.results_text.pack(pady=10, padx=10)

    def perform_search(self):
        query = self.search_entry.get().strip()
        self.results_text.delete(1.0, tk.END)
        self.results_text.insert(tk.END, f"Searching for: '{query}'...\n\n")
        results = matching.hybrid_search(query)        
        if not results:
            self.results_text.insert(tk.END, "No matches found.")
        else:
            for r in results:
                self.results_text.insert(tk.END, f"{r}\n")

    def setup_scrape_tab(self):
        frame_top = ttk.Frame(self.tab2)
        frame_top.pack(pady=10)
        lbl_count = ttk.Label(frame_top, text="How many new scripts would you like to add? (1-100):")
        lbl_count.pack(side=tk.LEFT, padx=5)
        self.spin_count = ttk.Spinbox(frame_top, from_=1, to=1000, width=5)
        self.spin_count.set(5)
        self.spin_count.pack(side=tk.LEFT, padx=5)
        self.btn_scrape = ttk.Button(frame_top, text="Start Scraping", command=self.start_scraping_thread)
        self.btn_scrape.pack(side=tk.LEFT, padx=20)
        self.log_text = scrolledtext.ScrolledText(self.tab2, width=90, height=25, font=("Arial", 10))
        self.log_text.pack(pady=10, padx=10)

    def log(self, message):
        self.log_text.insert(tk.END, message + "\n")
        self.log_text.see(tk.END)

    def start_scraping_thread(self):
        try:
            count = int(self.spin_count.get())
        except ValueError:
            messagebox.showerror("Invalid input, please enter a valid integer.")
            return

        self.btn_scrape.config(state=tk.DISABLED)
        self.log_text.delete(1.0, tk.END)
        t = threading.Thread(target=self.run_scraper_logic, args=(count,))
        t.daemon = True
        t.start()

    def run_scraper_logic(self, n_add):
        # load existing dataset if present
        if os.path.exists(import_requests.CSV_PATH):
            existing_df = pd.read_csv(import_requests.CSV_PATH)
            existing_movies = set(existing_df["movie"].tolist())
            self.log(f"Found existing dataset with {len(existing_movies)} scripts.")
        else:
            existing_df = pd.DataFrame(columns=["movie", "script"])
            existing_movies = set()
            self.log("No existing dataset found, starting fresh.")
        
        # fetch movie list
        movie_pages = import_requests.get_movie_pages()
        self.log(f"Found {len(movie_pages)} movie info pages on IMSDb")
        
        scripts, failed = [], []
        added_count = 0

        # iterate and skip already saved items
        for i, movie_page in enumerate(movie_pages):
            if added_count >= n_add:
                break

            movie_name = movie_page.split("/")[-1].replace("%20Script.html", "").replace("Movie%20Scripts/", "")
            if movie_name in existing_movies:
                self.log(f"[{i+1}] Skipping already saved: {movie_name}")
                continue
            self.log(f"[{i+1}] Movie page: {movie_name}")
            script_link = import_requests.get_script_link(movie_page)
            if not script_link:
                self.log("  Warning: no script link found")
                failed.append(movie_page)
                continue
            self.log(f"  Script link: {script_link}")
            script_text = import_requests.fetch_script(script_link)
            if script_text:
                scripts.append({"movie": movie_name, "script": script_text})
                existing_movies.add(movie_name)
                added_count += 1
                self.log(f"  Added {movie_name} ({added_count}/{n_add})")
            else:
                failed.append(script_link)

            # polite delay between requests
            time.sleep(1)
        
        # merge and save the results
        if scripts:
            new_df = pd.DataFrame(scripts)
            combined_df = pd.concat([existing_df, new_df], ignore_index=True)
            combined_df.to_csv(import_requests.CSV_PATH, index=False)
            self.log(f"\nAdded {len(new_df)} new scripts (total now {len(combined_df)}).")
        else:
            self.log("\nNo new scripts added.")
        
        # save failed attempts for later inspection
        if failed:
            pd.DataFrame({"failed_links": failed}).to_csv(import_requests.FAILED_PATH, index=False)
            self.log(f"Warning: {len(failed)} failed or skipped scripts logged in {import_requests.FAILED_PATH}")
            
        self.log("Done.")
        self.root.after(0, lambda: self.btn_scrape.config(state=tk.NORMAL))

if __name__ == "__main__":
    root = tk.Tk()
    app = MovieSearchApp(root)
    root.mainloop()