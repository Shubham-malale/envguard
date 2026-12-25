"""Check several dotenv fixtures against one contract using EnvGuard."""
import argparse
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path


def check(contract, files, schema=False, jobs=1, timeout=30):
    """Keep result order deterministic and isolate process failures per fixture."""
    if jobs not in range(1,9) or not 0 < timeout <= 300:
        raise ValueError("Choose 1–8 jobs and a timeout up to 300 seconds")
    mode,ref=("validate","--schema=") if schema else ("diff","--example=")
    def one(item):
        index,path=item
        args=[sys.executable,"-m","envguard",mode,ref+str(contract),"--env="+str(path),
              "--strict","--fail-on-extra","--json"]
        try:
            proc=subprocess.run(args,capture_output=True,text=True,timeout=timeout)
            payload=json.loads(proc.stdout)
            if (not isinstance(payload,dict) or payload.get("command")!=mode
                    or type(payload.get("exit_code")) is not int
                    or payload["exit_code"]!=proc.returncode or proc.returncode not in (0,1,2)
                    or payload.get("ok") is not (proc.returncode==0)):
                raise ValueError
            code=proc.returncode
        except subprocess.TimeoutExpired:
            return {"input":index,"exit":2,"result":"timeout"}
        except (OSError, ValueError, RecursionError):
            code=2
        return {"input":index,"exit":code,"result":("pass","mismatch","input or CLI error")[code]}
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        return list(pool.map(one,enumerate(files,1)))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    source=parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--example",type=Path)
    source.add_argument("--schema",type=Path)
    parser.add_argument("--json",action="store_true")
    parser.add_argument("--jobs",type=int,choices=range(1,9),default=1)
    parser.add_argument("--timeout",type=int,default=30,help="Seconds per fixture (1–300)")
    parser.add_argument("files",nargs="+",type=Path)
    options=parser.parse_args()
    try:
        rows=check(options.example or options.schema,options.files,bool(options.schema),options.jobs,options.timeout)
    except ValueError as error:
        parser.error(str(error))
    except (OSError,subprocess.TimeoutExpired,UnicodeError):
        parser.error("Could not run EnvGuard. Check the installation and file encoding.")
    if options.json:
        print(json.dumps(rows))
    else:
        for item in rows:
            print(f"Input {item['input']}: {item['result']}")
    sys.exit(max(row["exit"] for row in rows))
