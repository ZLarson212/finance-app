from flask import Flask, render_template, request, session, redirect, url_for, flash
import pandas as pd
import os
import plotly.express as px
import plotly.graph_objects as go
import time
from io import StringIO
from dotenv import load_dotenv
import sqlite3
from pymongo import MongoClient
from pymongo.errors import DuplicateKeyError
from bson import ObjectId
import certifi
import numpy as np
import yfinance as yf

load_dotenv()

client = MongoClient(os.getenv("mongo_URI"), tlsCAFile=certifi.where())

db = client.finapp_db

try:
    client.admin.command("ping")
    print("We are Mongo")
except Exception as e:
    print("We are not mongo - ", e)

users_collection = db.users
saved_selections_collection = db.saved_selections
user_portfolio_collection = db.user_portfolio

users_collection.create_index("username", unique=True)
saved_selections_collection.create_index([("user_id", 1), ("name", 1)], unique=True)
user_portfolio_collection.create_index("user_id", unique=True)

UPLOAD_FOLDER = "uploads"

app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY")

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

        # conn = sqlite3.connect("app.db")
        # cursor = conn.cursor()

        # try:
        #     cursor.execute("""
        #         INSERT INTO users (username, password)
        #         VALUES (?,?)
        #     """, (username, password))

        #     conn.commit()
        #     conn.close()

        #     return redirect(url_for("login"))
        
        # except sqlite3.IntegrityError:
        #     return "Username already exists"

        try:
            users_collection.insert_one({
                "username": username,
                "password": password
            })

            return redirect(url_for("login"))
        
        except DuplicateKeyError:
            return "Username already exists"
    
    return render_template("register.html")

#Login ------------------------------------------------------------
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]

        # conn = sqlite3.connect("app.db")
        # cursor = conn.cursor()

        # cursor.execute("""
        #     SELECT id FROM users
        #     WHERE username = ? AND password = ?
        # """, (username, password))

        # user = cursor.fetchone()
        # conn.close()

        # if user:
        #     session["user_id"] = user[0]
        #     return redirect("/")
        # else:
        #     return "Invalid login"

        user = users_collection.find_one({
            "username": username,
            "password": password
        })

        if user:
            session["user_id"] = str(user["_id"])
            session["username"] = user["username"]
            return redirect("/")
        else:
            flash("Invalid username or password")
            return redirect("/register")
    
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
    # saved_selections = []

    if user_id:
        # conn = sqlite3.connect("app.db")
        # cursor = conn.cursor()

        # cursor.execute("""
        #     SELECT id, name FROM saved_selections
        #     WHERE user_id = ?
        #     """, (user_id,))
        
        # saved_selections = cursor.fetchall()

        # conn.close()

        saved_selections = list(
            saved_selections_collection.find(
                {"user_id": user_id},
                {"name": 1}
            )
        )

        # print(saved_selections)
    
    chart_html = None
    stats = None
    data = None
    df_saved = None
    dfUser = None
    message = None

    # if "data" in session:
    #     df_saved = pd.read_json(StringIO(session["data"]), orient="records")

    if user_portfolio_collection.find_one({"user_id": user_id}) is not None:
        df_saved = pd.DataFrame(user_portfolio_collection.find_one({"user_id": user_id})["data"])
        # session["data"] = dfUser.to_json(orient="records")
        # df_saved = dfUser

    if request.method == "POST":
        
        selection_id = request.form.get("selection_id")
        action = request.form.get("action")

        # print(selection_id)

        if action == "load":
            # conn = sqlite3.connect("app.db")
            # cursor = conn.cursor()

            # cursor.execute("""
            #     SELECT data FROM saved_selections
            #     WHERE id = ? AND user_id = ?
            # """, (selection_id, user_id))

            # row = cursor.fetchone()

            # # print(row)

            # conn.close()

            row = saved_selections_collection.find_one({
                "user_id": user_id,
                "name": selection_id
            })



            if row:
                dfSaveLoad = pd.DataFrame.from_dict(row["data"])

                # session["loaded_data"] = dfSaveLoad.to_json(orient="records")

        elif action == "delete":
            # conn = sqlite3.connect("app.db")
            # cursor = conn.cursor()

            # cursor.execute("""
            #     DELETE FROM saved_selections
            #     WHERE id = ? AND user_id = ?
            # """, (selection_id, user_id))

            # # row = cursor.fetchone()
            # conn.commit()

            # # cursor.execute("""
            # #                SELECT id, name
            # #                FROM saved_selections
            # #                WHERE user_id = ?
            # #                """, (user_id,))
            
            # # saved_selections = cursor.fetchall()



            # conn.close()

            saved_selections_collection.delete_one({
                "user_id": user_id,
                "name": selection_id
            })

            return(redirect(url_for("index")))

            # if row:
            #     dfSaveLoad = pd.read_json(StringIO(row[0]), orient="records")

            #     print("SaveLoad", dfSaveLoad)

            #     session["loaded_data"] = dfSaveLoad.to_json(orient="records")


        df = None
        dfAdd = None
        dfUpload = None
        data_dict = None

        #Upload file
        file = request.files.get("file")

        #Get user input
        if request.form.get("price"):
            tickers = request.form.get("tickers")
            tickers = [str(x) for x in tickers.split(",")]

            price = request.form.get("price")
            price = [float(x) for x in price.split(",")]

            shares = request.form.get("shares")
            shares = [float(x) for x in shares.split(",")]

            fund = request.form.get("fund")
            fund = [str(x) for x in fund.split(",")]

            #Create Dataframe
            dfAdd = pd.DataFrame(data={"Ticker":tickers, "Buy Price":price, "Shares":shares, "Fund":fund})


        if file and file.filename != "":
            filepath = os.path.join(UPLOAD_FOLDER, file.filename)
            file.save(filepath)

            if file.filename.endswith(".csv"):
                dfUpload = pd.read_csv(filepath, names=["Ticker", "Buy Price", "Shares", "Fund"], header=None)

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

        df["Cap"] = df["Buy Price"]*df["Shares"]


        #this has to be enhanced to assimilate new data but for now will just save the initial file
        if df_saved is None:
            data_dict = df.to_dict(orient="records")
            user_portfolio_collection.insert_one({
                "user_id": user_id,
                "data": data_dict
            })

        # conn = sqlite3.connect("app.db")

        # df.to_sql(name="saved_data", con=conn, if_exists="replace", index=False)

        # conn.close()

        session["data"] = df.to_json(orient="records")

        selected_indices = request.form.getlist("selected_rows")
        if selected_indices and df is not None:
            # selected_indices = [int(i) for i in selected_indices]
            # df = df.iloc[selected_indices]

            selected_indices = [i for i in selected_indices]
            df = df[df['Ticker'].isin(selected_indices)]

        if "save_selection" in request.form and df is not None:
            user_id = session.get("user_id")
            name = request.form.get("selection_name")

            if user_id:
                json_data = df.to_dict(orient="records")

                saved_selections_collection.insert_one({
                    "user_id": user_id,
                    "name": name,
                    "data": json_data
                })

                # conn = sqlite3.connect("app.db")
                # cursor = conn.cursor()

                # cursor.execute("""
                #     INSERT INTO saved_selections (user_id, name, data)
                #     VALUES (? , ? , ?)
                # """, (user_id, name, json_data))

                # # print("Selection saved")

                # cursor.execute("""
                #     SELECT id, name
                #     FROM saved_selections
                #     WHERE user_id = ?
                #     """, (user_id,))
            
                # saved_selections = cursor.fetchall()

                # conn.commit()
                # conn.close()

                message = "Selection saved"
        
        #loading user specific saved data
        if "selection_id" in request.form:
            df = dfSaveLoad
        #dfUser = pd.read_json(StringIO(rows[0][2]), orient="records")


        if "reset" in request.form:
            session.pop("data", None)
            df = None


        if df is not None and not df.empty:
            # df['Spot'] = df['Price']*(3/df.index) #placeholder for live price
            # df['Change'] = df['Spot']/df['Price'] #color
            # df['Change'] = df.index/3 #color
            # print(df)

            #this is where the yfinance logic should go
            ticks = df['Ticker'].tolist()
            ticks = yf.Tickers(ticks)
            current_prices = {ticker: round(ticks.tickers[ticker].history(period="1d")["Close"].iloc[-1], 2) for ticker in ticks.tickers}
            
            
            change = ((df['Ticker'].map(current_prices)-df['Buy Price']) / df['Buy Price'])
            df['Change'] = round(change*100, 2)

            neg = [c for c in change if c < 0]
            neg_fit = [round(n/2,2) + 0.5 for n in neg] if neg else []

            pos = [c for c in change if c >= 0]
            pos_norm = [((p) / (max(pos))) for p in pos] if len(pos)>0 else []
            pos_fit = [round(p/2,2) + 0.5 for p in pos_norm] if pos else []

            change_norm = sorted(neg_fit+pos_fit)

            df = df.sort_values(by='Change', ascending=True).reset_index(drop=True)

            df['Color'] = change_norm

            # print(df)



            

            change_pct = 1+((df['Ticker'].map(current_prices)-df['Buy Price']) / df['Buy Price'])
            df['ChangePct'] = change_pct
            df['Value'] = df['ChangePct']*df['Cap'] #size

            #Generate stats
            stats = {
                "Portfolio" : df['Cap'].sum().round(2),
                "Count" : len(df)
            }

            fig = px.sunburst(df, path=['Fund','Ticker'], values='Value', names='Ticker',
                              color=df['Color'],
                              color_continuous_scale=[[0,'red'],[0.5,'white'],[1,'green']],
                              color_continuous_midpoint=0.5,
                              hover_data=['Change'],
                              custom_data=['Change'])
            fig.update_traces(texttemplate="%{label}<br>%{customdata[0]}%",textinfo="text")
            
            chart_html = fig.to_html(full_html=False)

            data = df.to_dict(orient="records")

            # print(df)


    return render_template("frontend.html",
                           data=data,
                           chart=chart_html,
                           stats=stats,
                           message=message,
                           saved_selections=saved_selections)
    
if __name__ == "__main__":
    # app.run(debug=True)


    app.run(
        host="0.0.0.0",
        port=5002,
        debug=True
    )


