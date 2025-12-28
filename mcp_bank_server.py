from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from sqlalchemy import (
    create_engine, Column, Integer, Float, String,
    ForeignKey, DateTime
)
from sqlalchemy.orm import sessionmaker, declarative_base
from datetime import datetime





DATABASE_URL = "sqlite:///./bank.db"

engine = create_engine(
    DATABASE_URL, connect_args={"check_same_thread": False}
)
SessionLocal = sessionmaker(bind=engine)
Base = declarative_base()

class Account(Base):
    __tablename__ = "accounts"
    id = Column(Integer, primary_key=True)
    name = Column(String)
    balance = Column(Float, default=0)

class Transaction(Base):
    __tablename__ = "transactions"
    id = Column(Integer, primary_key=True)
    account_id = Column(Integer)
    type = Column(String)
    amount = Column(Float)
    timestamp = Column(DateTime, default=datetime.utcnow)

Base.metadata.create_all(engine)




app = FastAPI(title="MCP Banking Server")






class ToolCall(BaseModel):
    name: str
    arguments: dict



#schema
TOOLS = {
    "create_account": {
        "description": "Create a new bank account",
        "input_schema": {
            "name": "string",
            "initial_deposit": "number"
        }
    },
    "deposit": {
        "description": "Deposit money into an account",
        "input_schema": {
            "account_id": "number",
            "amount": "number"
        }
    },
    "withdraw": {
        "description": "Withdraw money from an account",
        "input_schema": {
            "account_id": "number",
            "amount": "number"
        }
    },
    "get_balance": {
        "description": "Get account balance",
        "input_schema": {
            "account_id": "number"
        }
    },
    "get_transactions": {
        "description": "Get recent transactions",
        "input_schema": {
            "account_id": "number",
            "limit": "number"
        }
    }
}




#api

@app.get("/mcp/tools")
def list_tools():
    return TOOLS


@app.post("/mcp/call")
def call_tool(call: ToolCall):
    db = SessionLocal()

    if call.name == "create_account":
        name = call.arguments["name"]
        initial = call.arguments.get("initial_deposit", 0)

        account = Account(name=name, balance=initial)
        db.add(account)
        db.commit()
        db.refresh(account)

        if initial > 0:
            db.add(Transaction(
                account_id=account.id,
                type="deposit",
                amount=initial
            ))
            db.commit()

        return {
            "account_id": account.id,
            "balance": account.balance
        }

    if call.name == "deposit":
        acc = db.query(Account).get(call.arguments["account_id"])
        if not acc:
            raise HTTPException(404, "Account not found")

        amt = call.arguments["amount"]
        acc.balance += amt
        db.add(Transaction(
            account_id=acc.id,
            type="deposit",
            amount=amt
        ))
        db.commit()
        return {"balance": acc.balance}

    if call.name == "withdraw":
        acc = db.query(Account).get(call.arguments["account_id"])
        amt = call.arguments["amount"]

        if acc.balance < amt:
            raise HTTPException(400, "Insufficient funds")

        acc.balance -= amt
        db.add(Transaction(
            account_id=acc.id,
            type="withdrawal",
            amount=amt
        ))
        db.commit()
        return {"balance": acc.balance}

    if call.name == "get_balance":
        acc = db.query(Account).get(call.arguments["account_id"])
        return {"balance": acc.balance}

    if call.name == "get_transactions":
        acc_id = call.arguments["account_id"]
        limit = call.arguments.get("limit", 5)

        txs = db.query(Transaction)\
            .filter(Transaction.account_id == acc_id)\
            .order_by(Transaction.timestamp.desc())\
            .limit(limit)\
            .all()

        return [{
            "type": t.type,
            "amount": t.amount,
            "time": t.timestamp
        } for t in txs]

    raise HTTPException(400, "Unknown tool")
