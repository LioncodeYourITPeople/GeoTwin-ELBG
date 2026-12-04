# frozen_string_literal: true

# Decidim looks up the organization by request.host, which has no port.
# http://localhost:5010 and http://127.0.0.1:5010 both need that hostname.
org = Decidim::Organization.first
if org.nil?
  org = Decidim::Organization.create!(
    name: { "en" => "GeoTwin Participate" },
    host: "localhost",
    secondary_hosts: ["127.0.0.1"],
    description: {
      "en" => "Consultations and votes for the Nestos and Sandanski pilots."
    },
    default_locale: "en",
    available_locales: ["en"],
    reference_prefix: "GT",
    users_registration_mode: :enabled,
    tos_version: Time.current,
    badges_enabled: true,
    user_groups_enabled: false,
    send_welcome_notification: true,
    available_authorizations: [],
    external_domain_allowlist: ["localhost"],
    colors: { "primary" => "#1f4b3a", "secondary" => "#0f766e", "tertiary" => "#b45309" },
    file_upload_settings: Decidim::OrganizationSettings.default(:upload),
    smtp_settings: {
      "from" => "GeoTwin <participate@localhost>",
      "from_email" => "participate@localhost",
      "from_label" => "GeoTwin",
      "user_name" => "",
      "encrypted_password" => Decidim::AttributeEncryptor.encrypt(""),
      "address" => "localhost",
      "port" => "25"
    }
  )
  Decidim::ContentBlocksCreator.new(org).create_default!
  puts "[participate] Created organization #{org.host}"
else
  org.update!(host: "localhost", secondary_hosts: ["127.0.0.1"])
  puts "[participate] Organization host is #{org.host}"
end

# The first Keycloak sign-in asks the user to accept the terms. That page
# is what `id` is called on; without it the callback renders a 500.
unless Decidim::StaticPage.exists?(organization: org, slug: "terms-of-service")
  Decidim::System::CreateDefaultPages.call(org)
  puts "[participate] Created the default pages"
end

unless Decidim::StaticPageTopic.exists?(organization: org)
  Decidim::System::CreateDefaultHelpPages.call(org)
  puts "[participate] Created the help pages"
end
