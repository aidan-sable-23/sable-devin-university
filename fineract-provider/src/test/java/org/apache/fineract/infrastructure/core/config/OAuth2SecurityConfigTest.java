/**
 * Licensed to the Apache Software Foundation (ASF) under one
 * or more contributor license agreements. See the NOTICE file
 * distributed with this work for additional information
 * regarding copyright ownership. The ASF licenses this file
 * to you under the Apache License, Version 2.0 (the
 * "License"); you may not use this file except in compliance
 * with the License. You may obtain a copy of the License at
 *
 * http://www.apache.org/licenses/LICENSE-2.0
 *
 * Unless required by applicable law or agreed to in writing,
 * software distributed under the License is distributed on an
 * "AS IS" BASIS, WITHOUT WARRANTIES OR CONDITIONS OF ANY
 * KIND, either express or implied. See the License for the
 * specific language governing permissions and limitations
 * under the License.
 */
package org.apache.fineract.infrastructure.core.config;

import static org.apache.fineract.infrastructure.core.config.SecurityConfigTestSupport.PASSWORD;
import static org.apache.fineract.infrastructure.core.config.SecurityConfigTestSupport.SELF_SERVICE_USER;
import static org.apache.fineract.infrastructure.core.config.SecurityConfigTestSupport.STAFF_USER;
import static org.apache.fineract.infrastructure.core.config.SecurityConfigTestSupport.TENANT_HEADER;
import static org.apache.fineract.infrastructure.core.config.SecurityConfigTestSupport.VALID_TOKEN_PREFIX;
import static org.apache.fineract.infrastructure.core.config.SecurityConfigTestSupport.filterTypes;
import static org.apache.fineract.infrastructure.core.config.SecurityConfigTestSupport.request;
import static org.apache.fineract.infrastructure.core.config.SecurityConfigTestSupport.send;
import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.List;
import org.apache.fineract.infrastructure.core.config.SecurityConfigTestSupport.EnforcedTwoFactor;
import org.apache.fineract.infrastructure.core.config.SecurityConfigTestSupport.Exchange;
import org.apache.fineract.infrastructure.core.config.SecurityConfigTestSupport.NoTwoFactor;
import org.apache.fineract.infrastructure.security.domain.TFAccessToken;
import org.apache.fineract.infrastructure.security.filter.InsecureTwoFactorAuthenticationFilter;
import org.apache.fineract.infrastructure.security.filter.TenantAwareTenantIdentifierFilter;
import org.apache.fineract.infrastructure.security.service.TwoFactorService;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpHeaders;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.security.oauth2.server.resource.web.authentication.BearerTokenAuthenticationFilter;
import org.springframework.security.web.authentication.AuthenticationFilter;
import org.springframework.security.web.authentication.www.BasicAuthenticationFilter;
import org.springframework.security.web.context.SecurityContextHolderFilter;
import org.springframework.web.context.support.AnnotationConfigWebApplicationContext;

/**
 * The filter chain of {@link OAuth2SecurityConfig}, the OAuth2 resource server mode.
 */
class OAuth2SecurityConfigTest {

    private static final String OAUTH2_MODE = "fineract.security.oauth.enabled=true";

    private static AnnotationConfigWebApplicationContext context;

    @BeforeAll
    static void startContext() {
        context = SecurityConfigTestSupport.start(NoTwoFactor.class, OAUTH2_MODE);
    }

    @AfterAll
    static void closeContext() {
        context.close();
    }

    private static MockHttpServletRequest withToken(MockHttpServletRequest request, String username) {
        request.addHeader(HttpHeaders.AUTHORIZATION, "Bearer " + VALID_TOKEN_PREFIX + username);
        return request;
    }

    private static void assertUnauthenticatedJson(Exchange exchange) throws Exception {
        assertThat(exchange.status()).isEqualTo(401);
        assertThat(exchange.reachedResource()).isFalse();
        assertThat(exchange.response().getContentType()).startsWith("application/json");
        JsonNode body = new ObjectMapper().readTree(exchange.response().getContentAsString());
        assertThat(body.get("httpStatusCode").asText()).isEqualTo("401");
        assertThat(body.get("userMessageGlobalisationCode").asText()).isEqualTo("error.msg.not.authenticated");
    }

    @Test
    void onlyTheOAuth2ConfigurationIsActive() {
        assertThat(context.getBeanNamesForType(OAuth2SecurityConfig.class)).hasSize(1);
        assertThat(context.getBeanNamesForType(SecurityConfig.class)).isEmpty();
    }

    @Test
    void tenantFilterRunsRightAfterTheSecurityContextAndTwoFactorAfterAuthentication() {
        List<Class<?>> filters = filterTypes(context);
        int securityContext = filters.indexOf(SecurityContextHolderFilter.class);
        int bearer = filters.indexOf(BearerTokenAuthenticationFilter.class);

        assertThat(securityContext).isNotNegative();
        assertThat(filters.get(securityContext + 1)).isEqualTo(TenantAwareTenantIdentifierFilter.class);
        assertThat(bearer).isGreaterThan(securityContext + 1);
        assertThat(filters.get(bearer + 1)).isEqualTo(InsecureTwoFactorAuthenticationFilter.class);
    }

    @Test
    void chainHasNoBasicOrDPoPAuthenticationFilter() {
        assertThat(filterTypes(context)).doesNotContain(AuthenticationFilter.class, BasicAuthenticationFilter.class);
    }

    @Test
    void requestWithoutTokenGetsJson401() throws Exception {
        assertUnauthenticatedJson(send(context, request("GET", "/clients")));
    }

    @Test
    void validTokenReachesTheApi() throws Exception {
        Exchange exchange = send(context, withToken(request("GET", "/clients"), STAFF_USER));

        assertThat(exchange.status()).isEqualTo(200);
        assertThat(exchange.reachedResource()).isTrue();
    }

    @Test
    void malformedTokenAndTokenOfUnknownUserGetJson401() throws Exception {
        MockHttpServletRequest malformed = request("GET", "/clients");
        malformed.addHeader(HttpHeaders.AUTHORIZATION, "Bearer garbage");

        assertUnauthenticatedJson(send(context, malformed));
        assertUnauthenticatedJson(send(context, withToken(request("GET", "/clients"), "nobody")));
    }

    @Test
    void basicCredentialsAreNotAccepted() throws Exception {
        MockHttpServletRequest request = request("GET", "/clients");
        HttpHeaders headers = new HttpHeaders();
        headers.setBasicAuth(STAFF_USER, PASSWORD);
        request.addHeader(HttpHeaders.AUTHORIZATION, headers.getFirst(HttpHeaders.AUTHORIZATION));

        assertUnauthenticatedJson(send(context, request));
    }

    @Test
    void basicLoginEndpointsGetJson401WithAndWithoutToken() throws Exception {
        assertUnauthenticatedJson(send(context, request("POST", "/authentication")));
        assertUnauthenticatedJson(send(context, request("POST", "/self/authentication")));
        assertUnauthenticatedJson(send(context, withToken(request("POST", "/authentication"), STAFF_USER)));
        assertUnauthenticatedJson(send(context, withToken(request("POST", "/self/authentication"), SELF_SERVICE_USER)));
    }

    @Test
    void missingOrUnknownTenantIsRejectedBeforeTheTokenIsChecked() throws Exception {
        MockHttpServletRequest noTenant = request("GET", "/clients");
        noTenant.removeHeader(TENANT_HEADER);
        MockHttpServletRequest unknownTenant = request("GET", "/clients");
        unknownTenant.removeHeader(TENANT_HEADER);
        unknownTenant.addHeader(TENANT_HEADER, "unknown");

        assertThat(send(context, noTenant).status()).isEqualTo(400);
        assertThat(send(context, unknownTenant).status()).isEqualTo(400);
    }

    @Test
    void selfServiceUserCannotReachStaffEndpoints() throws Exception {
        Exchange get = send(context, withToken(request("GET", "/clients"), SELF_SERVICE_USER));
        Exchange post = send(context, withToken(request("POST", "/clients"), SELF_SERVICE_USER));

        assertThat(get.status()).isEqualTo(403);
        assertThat(get.reachedResource()).isFalse();
        assertThat(post.status()).isEqualTo(403);
        assertThat(post.reachedResource()).isFalse();
    }

    @Test
    void selfServiceUserReachesSelfServiceEndpoints() throws Exception {
        Exchange exchange = send(context, withToken(request("GET", "/self/userdetails"), SELF_SERVICE_USER));

        assertThat(exchange.status()).isEqualTo(200);
        assertThat(exchange.reachedResource()).isTrue();
    }

    @Test
    void staffUserCannotReachSelfServiceEndpoints() throws Exception {
        Exchange exchange = send(context, withToken(request("GET", "/self/userdetails"), STAFF_USER));

        assertThat(exchange.status()).isEqualTo(403);
        assertThat(exchange.reachedResource()).isFalse();
    }

    @Test
    void twoFactorTokenIsRequiredWhenTwoFactorIsEnabled() throws Exception {
        try (AnnotationConfigWebApplicationContext twoFactor = SecurityConfigTestSupport.start(EnforcedTwoFactor.class, OAUTH2_MODE)) {
            TFAccessToken validToken = mock(TFAccessToken.class);
            when(validToken.isValid()).thenReturn(true);
            when(twoFactor.getBean(TwoFactorService.class).fetchAccessTokenForUser(any(), eq("valid"))).thenReturn(validToken);

            Exchange withoutToken = send(twoFactor, withToken(request("GET", "/clients"), STAFF_USER));
            Exchange requestToken = send(twoFactor, withToken(request("POST", "/twofactor"), STAFF_USER));
            MockHttpServletRequest invalid = withToken(request("GET", "/clients"), STAFF_USER);
            invalid.addHeader("Fineract-Platform-TFA-Token", "invalid");
            MockHttpServletRequest valid = withToken(request("GET", "/clients"), STAFF_USER);
            valid.addHeader("Fineract-Platform-TFA-Token", "valid");

            assertThat(withoutToken.status()).isEqualTo(403);
            assertThat(withoutToken.reachedResource()).isFalse();
            assertThat(requestToken.reachedResource()).isTrue();
            assertThat(send(twoFactor, invalid).status()).isEqualTo(401);
            assertThat(send(twoFactor, valid).reachedResource()).isTrue();
        }
    }
}
