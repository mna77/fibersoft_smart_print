app_name = "fibersoft_smart_print"
app_title = "Fibersoft Smart Print Studio"
app_publisher = "Fibersoft"
app_description = "Visual print designer and template manager for Fibersoft ERP"
app_email = "info@fibersoft.online"
app_license = "mit"
app_logo_url = "/assets/fibersoft_smart_print/images/logo.svg"

add_to_apps_screen = [
	{
		"name": "fibersoft_smart_print",
		"logo": "/assets/fibersoft_smart_print/images/logo.svg",
		"title": "Smart Print Studio",
		"route": "/app/smart-print",
		"has_permission": "fibersoft_smart_print.api.studio.can_design",
	}
]

# Desk-wide script: adds "Smart Print Studio" to form menus and applies template rules
app_include_js = "fsp_desk.bundle.js"

# Jinja helper used by the published Print Format stubs
jinja = {
	"methods": [
		"fibersoft_smart_print.renderer.jinja.smart_print_render",
	]
}

before_install = "fibersoft_smart_print.install.before_install"
after_install = "fibersoft_smart_print.install.after_install"
after_migrate = "fibersoft_smart_print.install.after_migrate"
before_uninstall = "fibersoft_smart_print.install.before_uninstall"

# PDF post-processing (page watermarks / backgrounds) for Smart Print formats
pdf_generator = "fibersoft_smart_print.renderer.pdf.pdf_generator"
on_print_pdf = "fibersoft_smart_print.renderer.pdf.on_print_pdf"

permission_query_conditions = {
	"Smart Print Template": "fibersoft_smart_print.permissions.template_query",
	"Smart Print Asset": "fibersoft_smart_print.permissions.asset_query",
}

has_permission = {
	"Smart Print Template": "fibersoft_smart_print.permissions.template_has_permission",
	"Smart Print Asset": "fibersoft_smart_print.permissions.asset_has_permission",
}

doc_events = {
	"Print Format": {
		"on_trash": "fibersoft_smart_print.smart_print.doctype.smart_print_template.smart_print_template.on_print_format_trash",
	}
}
