# frozen_string_literal: true

# Two Keycloak realms, one Decidim. The dashboard links straight at
# /users/auth/nestos and /users/auth/sandanski, so those GET requests must
# be allowed. The callback still checks the OIDC state.
require "omniauth_openid_connect"

public_url = ENV.fetch("PARTICIPATE_PUBLIC_URL", "http://localhost:5010").chomp("/")
keycloak_url = ENV.fetch("KEYCLOAK_URL", "http://localhost:8080").chomp("/")
client_id = ENV.fetch("PARTICIPATE_OIDC_CLIENT_ID", "geotwin-participate")
client_secret = ENV.fetch("PARTICIPATE_OIDC_CLIENT_SECRET", "")

# Keycloak on this stack is plain HTTP. Discovery defaults to HTTPS.
SWD.url_builder = URI::HTTP
WebFinger.url_builder = URI::HTTP

omniauth = Rails.application.secrets[:omniauth] ||= {}
%i[nestos sandanski].each do |realm|
  omniauth[realm] = {
    enabled: client_secret.present?,
    icon: "login-box-line"
  }
end

OmniAuth.config.path_prefix = "/users/auth"

# Decidim's CSRF hook runs during boot and then allows only POST.
# The dashboard opens these URLs with a normal link, so GET has to stay allowed.
Rails.application.config.after_initialize do
  OmniAuth.config.allowed_request_methods = [:get, :post]
  OmniAuth.config.silence_get_warning = true
  OmniAuth.config.request_validation_phase = nil
end

issuer_host = URI.parse(keycloak_url)

Rails.application.config.middleware.use OmniAuth::Builder do
  %i[nestos sandanski].each do |realm|
    provider(
      :openid_connect,
      name: realm,
      scope: [:openid, :email, :profile],
      response_type: :code,
      discovery: true,
      issuer: "#{keycloak_url}/realms/#{realm}",
      uid_field: "sub",
      client_auth_method: :basic,
      client_options: {
        scheme: issuer_host.scheme,
        host: issuer_host.host,
        port: issuer_host.port,
        identifier: client_id,
        secret: client_secret,
        redirect_uri: "#{public_url}/users/auth/#{realm}/callback"
      }
    )
  end
end
