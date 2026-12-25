"""Check several dotenv fixtures against one contract using EnvGuard."""
import argparse
import json
import subprocess
import sys
from pathlib import Path


def check(contract,files,schema=False):
    results=[]
    mode,ref=("validate","--schema=") if schema else ("diff","--example=")
    for index,path in enumerate(files,1):
        args=[sys.executable,"-m","envguard",mode,ref+str(contract),"--env="+str(path),
              "--strict","--fail-on-extra","--json"]
        proc=subprocess.run(args,capture_output=True,text=True,timeout=30)
        try:
            payload=json.loads(proc.stdout)
            if not isinstance(payload,dict) or payload.get("command")!=mode or payload.get("exit_code")!=proc.returncode or proc.returncode not in (0,1,2):
                raise ValueError
            code=proc.returncode
        except ValueError:
            code=2
        results.append({"input":index,"exit":code,"result":("pass","mismatch","input or CLI error")[code]})
    return results


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    source=parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--example",type=Path)
    source.add_argument("--schema",type=Path)
    parser.add_argument("--json",action="store_true")
    parser.add_argument("files",nargs="+",type=Path)
    options=parser.parse_args()
    try:
        rows=check(options.example or options.schema,options.files,bool(options.schema))
    except (OSError,subprocess.TimeoutExpired,UnicodeError):
        parser.error("Could not run EnvGuard. Check the installation and file encoding.")
    if options.json:
        print(json.dumps(rows))
    else:
        for item in rows:
            print(f"Input {item['input']}: {item['result']}")
    sys.exit(max(row["exit"] for row in rows))
