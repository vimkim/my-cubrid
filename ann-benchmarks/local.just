host := env_var_or_default("HOST", "0.0.0.0")
dev2_host := "192.168.4.2"
port := env_var_or_default("PORT", "8000")

# List available local ann-benchmarks recipes.
[private]
default:
    @just --list

# Run random-xs-20-angular locally with n2.
run-xs-n2-local:
    python run.py --dataset random-xs-20-angular --algorithm n2 --local --force --parallism 8

# Run random-xs-20-angular locally with cubrid.
run-xs-cubrid_faiss-local:
    python run.py --dataset random-xs-20-angular --algorithm cubrid --local --force --parallism 8

# Generate scatter benchmark website under websites/temp.
create-website:
    mkdir -p websites/temp
    python create_website.py --outputdir websites/temp --scatter

# Serve generated websites directory on all interfaces.
serve-website:
    miniserve -i {{ host }} -p {{ port }} websites

# Serve generated websites directory on the dev2 interface.
serve-website-dev2:
    miniserve -i {{ dev2_host }} -p {{ port }} websites
