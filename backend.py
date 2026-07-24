from flask import Flask, render_template, request, session, redirect, url_for
import pandas as pd
import os
import plotly.express as px
import plotly.graph_objects as go
import time
from io import StringIO
import sqlite3
import numpy as np

UPLOAD_FOLDER = "uploads"

app = Flask(__name__)
app.secret_key = "secretkeyy"

#Persistent Database ---------------------------------------------------
def init_db():
    conn = sqlite3.connect("app.db")
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY,
            username TEXT UNIQUE,
            password TEXT
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS saved_selections (
            id INTEGER PRIMARY KEY,
            user_id INTEGER,
            name TEXT,
            data TEXT,
            FOREIGN KEY(user_id) REFERENCES users(id)
        )
    """)

    conn.commit()
    conn.close()

if not os.path.exists("app.db"):
    init_db()

#Register ----------------------------------------------------------
@app.route("/register", methods=["GET","POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")

        conn = sqlite3.connect("app.db")
        cursor = conn.cursor()

        try:
            cursor.execute("""
                INSERT INTO users (username, password)
                VALUES (?,?)
            """, (username, password))

            conn.commit()
            conn.close()

            return redirect(url_for("login"))
        
        except sqlite3.IntegrityError:
            return "Username already exists"
    
    return render_template("register.html")

#Login ------------------------------------------------------------
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]

        conn = sqlite3.connect("app.db")
        cursor = conn.cursor()

        cursor.execute("""
            SELECT id FROM users
            WHERE username = ? AND password = ?
        """, (username, password))

        user = cursor.fetchone()
        conn.close()

        if user:
            session["user_id"] = user[0]
            return redirect("/")
        else:
            return "Invalid login"
    
    return render_template("login.html")

#Logout ------------------------------------------------------------
@app.route("/logout")
def logout():
    session.pop("user_id", None)
    #sesssion.pop("data", None)
    return redirect("/login")

#Data --------------------------------------------------------------
@app.route("/", methods = ["GET", "POST"])
def index():

    if "user_id" not in session:
        return redirect("/register")

    user_id = session.get("user_id")
    saved_selections = []

    if user_id:
        conn = sqlite3.connect("app.db")
        cursor = conn.cursor()

        cursor.execute("""
            SELECT id, name FROM saved_selections
            WHERE user_id = ?
            """, (user_id,))
        
        saved_selections = cursor.fetchall()

        conn.close()
    
    chart_html = None
    stats = None
    data = None
    df_saved = None
    dfUser = None
    message = None

    if "data" in session:
        df_saved = pd.read_json(StringIO(session["data"]), orient="records")

    if request.method == "POST":
        
        selection_id = request.form.get("selection_id")
        action = request.form.get("action")

        print(selection_id)

        if action == "load":
            conn = sqlite3.connect("app.db")
            cursor = conn.cursor()

            cursor.execute("""
                SELECT data FROM saved_selections
                WHERE id = ? AND user_id = ?
            """, (selection_id, user_id))

            row = cursor.fetchone()

            print(row)

            conn.close()

            if row:
                dfSaveLoad = pd.read_json(StringIO(row[0]), orient="records")

                print("SaveLoad", dfSaveLoad)

                session["loaded_data"] = dfSaveLoad.to_json(orient="records")

        elif action == "delete":
            conn = sqlite3.connect("app.db")
            cursor = conn.cursor()

            cursor.execute("""
                DELETE FROM saved_selections
                WHERE id = ? AND user_id = ?
            """, (selection_id, user_id))

            # row = cursor.fetchone()

            cursor.execute("""
                           SELECT id, name
                           FROM saved_selections
                           WHERE user_id = ?
                           """, (user_id,))
            
            saved_selections = cursor.fetchall()


            conn.commit()
            conn.close()

            # if row:
            #     dfSaveLoad = pd.read_json(StringIO(row[0]), orient="records")

            #     print("SaveLoad", dfSaveLoad)

            #     session["loaded_data"] = dfSaveLoad.to_json(orient="records")


        df = None
        dfAdd = None
        dfUpload = None

        #Upload file
        file = request.files.get("file")

        #Get user input
        if request.form.get("price"):
            tickers = request.form.get("tickers")
            tickers = [str(x) for x in tickers.split(",")]

            price = request.form.get("price")
            price = [int(x) for x in price.split(",")]

            shares = request.form.get("shares")
            shares = [int(x) for x in shares.split(",")]

            fund = request.form.get("fund")
            fund = [str(x) for x in fund.split(",")]

            #Create Dataframe
            dfAdd = pd.DataFrame(data={"Ticker":tickers, "Buy Price":price, "Shares":shares, "Fund":fund})
            dfAdd["Cap"] = dfAdd["Buy Price"]*dfAdd["Shares"]

        if file and file.filename != "":
            filepath = os.path.join(UPLOAD_FOLDER, file.filename)
            file.save(filepath)

            if file.filename.endswith(".csv"):
                dfUpload = pd.read_csv(filepath)

            elif file.filename.endswith(".xlsx"):
                dfUpload = pd.read_excel(filepath)

            elif file.filename.endswith(".xls"):
                dfUpload = pd.read_excel(filepath)

            else:
                return "Unsupported file type"
            
            allowed_extensions = (".csv", ".xlsx", ".xls")
            if not file.filename.endswith(allowed_extensions):
                return "Only CSV or Excel files allowed"
            
            if not file or file.filename == "":
                return render_template("frontend.html", chart=None, stats=None)
            
        if dfUpload is None:
            df = dfAdd
        
        elif dfAdd is None:
            df = dfUpload
        
        else:
            df = pd.concat([dfUpload,dfAdd], ignore_index=True)

        if df is not None and df_saved is not None:
            df = pd.concat([df_saved, df], ignore_index=True)

        elif df is None and df_saved is not None:
            df = df_saved

        if df is not None:
            df = df.reset_index(drop=True)

        session["data"] = df.to_json(orient="records")

        selected_indices = request.form.getlist("selected_rows")
        if selected_indices and df is not None:
            selected_indices = [int(i) for i in selected_indices]
            df = df.iloc[selected_indices]

            print("indices selected:", df.index)

            print(df)
        if "save_selection" in request.form and df is not None:
            user_id = session.get("user_id")
            name = request.form.get("selection_name")

            print("not none")

            if user_id:
                json_data = df.to_json(orient="records")

                conn = sqlite3.connect("app.db")
                cursor = conn.cursor()

                print("Saving selection...")
                print("User ID:", user_id)
                print("JSON Data:", json_data)

                cursor.execute("""
                    INSERT INTO saved_selections (user_id, name, data)
                    VALUES (? , ? , ?)
                """, (user_id, name, json_data))

                print("Selection saved")

                cursor.execute("""
                    SELECT id, name
                    FROM saved_selections
                    WHERE user_id = ?
                    """, (user_id,))
            
                saved_selections = cursor.fetchall()

                conn.commit()

                print("Committed")

                conn.close()

                message = "Selection saved"
        
        #loading user specific saved data
        if "selection_id" in request.form:
            df = pd.read_json(StringIO(session["loaded_data"]), orient="records")
        #dfUser = pd.read_json(StringIO(rows[0][2]), orient="records")


        if "reset" in request.form:
            session.pop("data", None)
            df = None

        if df is not None and not df.empty:
            # df['Spot'] = df['Price']*(3/df.index) #placeholder for live price
            # df['Change'] = df['Spot']/df['Price'] #color
            df['Change'] = df.index/3 #color
            df['Value'] = df['Change']*df['Cap'] #size

            #this is where the yfinance logic should go

            #Generate stats
            stats = {
                "Portfolio" : df['Cap'].sum(),
                "Count" : len(df)
            }

            fig = px.sunburst(df, path=['Fund','Ticker'], values='Cap', names='Ticker',
                              color=df['Change'],
                              color_continuous_scale=[[0,'red'],[0.5,'white'],[1,'green']],
                              color_continuous_midpoint=1)
            
            chart_html = fig.to_html(full_html=False)

            data = df.to_dict(orient="records")

            print(df)


    return render_template("frontend.html",
                           data=data,
                           chart=chart_html,
                           stats=stats,
                           message=message,
                           saved_selections=saved_selections)
    
if __name__ == "__main__":
    app.run(debug=True)



